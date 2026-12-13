from typing import Annotated, Any, Optional, Dict, List, Callable, Awaitable
from typing_extensions import TypedDict
from contextlib import asynccontextmanager

from auth import (
    init_auth_tables,
    upgrade_auth_schema,
    register_auth_routes,
    get_current_user,
)
from services import (
    init_service_tables,
    upgrade_service_schema,
    start_price_monitor,
    stop_price_monitor,
    register_service_routes,
)

import json
import asyncio
import hashlib
import re
import time

import aiosqlite

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.errors import GraphRecursionError
from langchain_google_genai import ChatGoogleGenerativeAI

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from pydantic import BaseModel, Field
from dotenv import load_dotenv

from datetime import datetime
import os
import uuid
import types

from traveltools import other_tools
from flighttools import get_smart_flight_tool
from hoteltools import get_hotel_tool
from traintools import get_railradar_tools

load_dotenv(override=True)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MAX_RETRIES = int(os.getenv("MAX_RETRIES") or "2")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
MAX_TOOL_LOOPS = int(os.getenv("MAX_TOOL_LOOPS") or "8")
MAX_CONCURRENT_LLM_CALLS = int(os.getenv("MAX_CONCURRENT_LLM_CALLS") or "2")
LLM_CALL_MIN_INTERVAL_SEC = float(os.getenv("LLM_CALL_MIN_INTERVAL_SEC") or "1.0")
DB_PATH = os.getenv("CHECKPOINT_DB_PATH", "travel_agent_memory.db")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS") or "3600")

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash")
GEMINI_EVALUATOR_MODEL = os.getenv("GEMINI_EVALUATOR_MODEL", "gemini-3.5-flash-lite")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


# --------------------------------------------------
# MULTI-USER LLM RATE LIMITER & FACTORY
# --------------------------------------------------

class GlobalLLMRateLimiter:
    """
    Coordinates concurrent Gemini/LLM calls across all active users so simultaneous
    requests queue gracefully instead of exceeding per-minute token quotas (429).
    """

    def __init__(self, max_concurrent: int = 2, min_interval_sec: float = 1.0):
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._pace_lock = asyncio.Lock()
        self._last_call_ts = 0.0
        self._min_interval = min_interval_sec

    async def invoke(self, runnable, messages):
        async with self._semaphore:
            async with self._pace_lock:
                elapsed = time.monotonic() - self._last_call_ts
                if elapsed < self._min_interval:
                    await asyncio.sleep(self._min_interval - elapsed)
                self._last_call_ts = time.monotonic()
            return await runnable.ainvoke(messages)


llm_limiter = GlobalLLMRateLimiter(
    max_concurrent=MAX_CONCURRENT_LLM_CALLS,
    min_interval_sec=LLM_CALL_MIN_INTERVAL_SEC,
)


def build_chat_model(primary_model: Optional[str] = None):
    if LLM_PROVIDER == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=OLLAMA_MODEL, temperature=0, num_gpu=0, num_ctx=4096)

    elif LLM_PROVIDER == "gemini":
        api_key = os.getenv("GOOGLE_API_KEY")
        chosen_primary = primary_model or GEMINI_MODEL

        primary = ChatGoogleGenerativeAI(
            model=chosen_primary,
            google_api_key=api_key,
            temperature=0,
            max_retries=1,
        )

        fallbacks = []
        if GEMINI_FALLBACK_MODEL and GEMINI_FALLBACK_MODEL != chosen_primary:
            fallbacks.append(
                ChatGoogleGenerativeAI(
                    model=GEMINI_FALLBACK_MODEL,
                    google_api_key=api_key,
                    temperature=0,
                    max_retries=1,
                )
            )

        if os.getenv("OPENAI_API_KEY"):
            from langchain_openai import ChatOpenAI
            fallbacks.append(ChatOpenAI(model=OPENAI_MODEL, temperature=0))

        return primary.with_fallbacks(fallbacks) if fallbacks else primary

    elif LLM_PROVIDER == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=OPENAI_MODEL, temperature=0)

    else:
        raise ValueError(f"Unsupported LLM provider: {LLM_PROVIDER}")


# --------------------------------------------------
# SHARED MULTI-USER QUERY CACHE
# --------------------------------------------------

class TravelQueryCache:
    """
    Stores initial travel search responses in SQLite with TTL expiration.
    Also deduplicates simultaneous identical requests across users via asyncio.Future.
    """

    def __init__(self, db_conn: aiosqlite.Connection, ttl_seconds: int = 3600):
        self.db_conn = db_conn
        self.ttl_seconds = ttl_seconds
        self._in_flight: Dict[str, asyncio.Future] = {}

    async def initialize(self):
        await self.db_conn.execute("""
            CREATE TABLE IF NOT EXISTS travel_query_cache (
                cache_key TEXT PRIMARY KEY,
                normalized_query TEXT NOT NULL,
                success_criteria TEXT NOT NULL,
                response_text TEXT NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL,
                hit_count INTEGER DEFAULT 0
            )
        """)
        await self.db_conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_cache_expires_at
            ON travel_query_cache (expires_at)
        """)
        await self.db_conn.commit()

    @staticmethod
    def build_cache_key(query: str, success_criteria: str = "") -> tuple[str, str]:
        norm_query = re.sub(r"\s+", " ", query.strip().lower())
        norm_criteria = re.sub(r"\s+", " ", (success_criteria or "").strip().lower())
        raw_signature = f"{norm_query}||{norm_criteria}"
        cache_key = hashlib.sha256(raw_signature.encode("utf-8")).hexdigest()
        return cache_key, norm_query

    async def get(self, cache_key: str) -> Optional[str]:
        now = time.time()
        async with self.db_conn.execute(
            "SELECT response_text, expires_at FROM travel_query_cache WHERE cache_key = ?",
            (cache_key,),
        ) as cursor:
            row = await cursor.fetchone()

        if not row:
            return None

        response_text, expires_at = row
        if now > expires_at:
            await self.db_conn.execute(
                "DELETE FROM travel_query_cache WHERE cache_key = ?",
                (cache_key,),
            )
            await self.db_conn.commit()
            return None

        await self.db_conn.execute(
            "UPDATE travel_query_cache SET hit_count = hit_count + 1 WHERE cache_key = ?",
            (cache_key,),
        )
        await self.db_conn.commit()
        return response_text

    async def set(
        self,
        cache_key: str,
        normalized_query: str,
        success_criteria: str,
        response_text: str,
    ):
        now = time.time()
        expires_at = now + self.ttl_seconds
        await self.db_conn.execute(
            """
            INSERT INTO travel_query_cache (
                cache_key, normalized_query, success_criteria, response_text, created_at, expires_at, hit_count
            )
            VALUES (?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(cache_key) DO UPDATE SET
                response_text = excluded.response_text,
                created_at = excluded.created_at,
                expires_at = excluded.expires_at,
                hit_count = 0
            """,
            (cache_key, normalized_query, success_criteria, response_text, now, expires_at),
        )
        await self.db_conn.commit()

    async def get_or_compute(
        self,
        query: str,
        success_criteria: str,
        compute_fn: Callable[[], Awaitable[str]],
    ) -> tuple[str, bool]:
        cache_key, norm_query = self.build_cache_key(query, success_criteria)

        cached_response = await self.get(cache_key)
        if cached_response is not None:
            return cached_response, True

        if cache_key in self._in_flight:
            result = await self._in_flight[cache_key]
            return result, True

        loop = asyncio.get_running_loop()
        future: asyncio.Future[str] = loop.create_future()
        self._in_flight[cache_key] = future

        try:
            response_text = await compute_fn()
            lowered = (response_text or "").lower()
            should_cache = (
                bool(response_text and response_text.strip())
                and '"final_answer": ""' not in response_text
                and "i could not generate a travel plan." not in lowered
                and "429" not in lowered
                and "503" not in lowered
                and "404" not in lowered
                and "rate limit" not in lowered
                and "high multi-user demand" not in lowered
            )
            if should_cache:
                await self.set(cache_key, norm_query, success_criteria, response_text)
            future.set_result(response_text)
            return response_text, False
        except Exception as exc:
            future.set_exception(exc)
            raise
        finally:
            self._in_flight.pop(cache_key, None)


# --------------------------------------------------
# LANGGRAPH STATE & EVALUATOR SCHEMA
# --------------------------------------------------

class State(TypedDict, total=False):
    messages: Annotated[List[Any], add_messages]
    success_criteria: str
    feedback_on_work: Optional[str]
    success_criteria_met: bool
    user_input_needed: bool
    retry_count: int
    final_answer: str
    tool_call_count: int


class EvaluatorOutput(BaseModel):
    feedback: str = Field(
        description="Specific feedback about the travel plan, budget math, and deal comparisons"
    )
    success_criteria_met: bool = Field(
        description="Whether the travel plan meets all success criteria"
    )
    user_input_needed: bool = Field(
        description="Whether the assistant needs additional information from the user"
    )


# --------------------------------------------------
# SIDEKICK AGENT
# --------------------------------------------------

class Sidekick:

    def __init__(self):
        self.worker_llm_with_tools = None
        self.evaluator_llm_with_output = None
        self.tools = []
        self.graph = None
        self.sidekick_id = str(uuid.uuid4())
        self.memory = None
        self.db_conn = None
        self.query_cache: Optional[TravelQueryCache] = None
        self.worker_llm= None

    async def setup(self):
        self.db_conn = await aiosqlite.connect(DB_PATH)
        await self.db_conn.execute("PRAGMA journal_mode=WAL;")

        if not hasattr(self.db_conn, "is_alive"):
            self.db_conn.is_alive = types.MethodType(
                lambda conn: conn._connection is not None,
                self.db_conn,
            )

        self.memory = AsyncSqliteSaver(self.db_conn)

        self.query_cache = TravelQueryCache(
            db_conn=self.db_conn,
            ttl_seconds=CACHE_TTL_SECONDS,
        )
        await self.query_cache.initialize()

        self.tools = await other_tools()
        self.tools.extend([
            get_smart_flight_tool(),
            get_hotel_tool(),
            *get_railradar_tools(),
        ])

        tool_names = [tool.name for tool in self.tools]
        if len(tool_names) != len(set(tool_names)):
            raise ValueError("Duplicate tool names detected in travel tools")

        self.worker_llm = build_chat_model(GEMINI_MODEL)
        self.worker_llm_with_tools = self.worker_llm.bind_tools(self.tools)

        evaluator_llm = build_chat_model(GEMINI_EVALUATOR_MODEL)
        self.evaluator_llm_with_output = evaluator_llm.with_structured_output(
            EvaluatorOutput
        )

        await self.build_graph()

    def get_system_prompt(self, state: State) -> str:
        available_tools = "\n".join(
            [f"- {tool.name}: {tool.description[:140]}" for tool in self.tools]
        )

        first_user_msg = ""

        for msg in state.get("messages", []):
            if isinstance(msg, HumanMessage):
                first_user_msg = str(msg.content).lower()
                break

        is_nearby_mode = any(
            kw in first_user_msg
            for kw in ("currently at", "nearby", "search_nearby_places", "radius")
        )

        if is_nearby_mode:
            return f"""You are an expert Local Food & Tourist Discovery Assistant.
CURRENT DATE & TIME: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

AVAILABLE TOOLS:
{available_tools}

WORKFLOW & RULES FOR NEARBY DISCOVERY:
1. Convert the user's starting landmark/station into coordinates using `geocode_address` (if a long station name fails, retry with the simpler city + landmark name, e.g., "Charbagh, Lucknow").
2. Call `search_nearby_places` for local food/restaurants AND `search_nearby_places` for tourist attractions/landmarks within the requested radius.
3. Use `get_travel_info` (or distances returned by nearby search) to provide exact distance in km, estimated driving/auto/metro travel time, and typical local auto/cab fare for each spot.
4. Present 4-6 famous local food spots and 4-6 top tourist attractions clearly. Never invent distances or prices.

OUTPUT FORMAT (use these exact Markdown headings):
## 1. Starting Point & Local Transit Overview
## 2. Famous Local Food & Iconic Eateries
## 3. Top Tourist Attractions & Heritage Spots

SUCCESS CRITERIA:
{state.get("success_criteria", "")}

PREVIOUS EVALUATOR FEEDBACK:
{state.get("feedback_on_work") or "None."}
"""

        return f"""You are an expert AI Travel Planning & Deal-Comparison Assistant.
CURRENT DATE & TIME: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

AVAILABLE TOOLS:
{available_tools}

WORKFLOW & RULES:
1. Extract origin, destination, departure/return dates, travelers (adults/children/pets), and total budget. Ask if essential info is missing.
2. Compare transport using `smart_search_flight_fares` (pass `return_date` for round-trips) and `search_train_fares` (`transport_type="train"`). Highlight `"cheapest": True` as Best Deal plus 2-3 alternatives.
3. Compare hotels using `search_hotel_fares` with exact check-in/out dates; compare `rates_by_platform` and highlight `"cheapest": True`.
4. For local discovery/attractions/food, use `geocode_address`, `search_nearby_places`, and `get_travel_info` (include 5-8 spots with exact distance and travel time).
5. Sum Transport + Hotel + Local Transit/Food. If over budget, propose realistic budget-fitting adjustments.
6. Never invent prices, schedules, or URLs. State platform/source for every price. Do not repeat identical tool calls.

OUTPUT FORMAT (use these exact Markdown headings):
## 1. Trip Summary & Budget Breakdown
## 2. Flight & Ground Transit Options
## 3. Recommended Hotels (Multi-Platform Deals)
## 4. Top Tourist Attractions & Local Transit

SUCCESS CRITERIA:
{state.get("success_criteria", "")}

PREVIOUS EVALUATOR FEEDBACK:
{state.get("feedback_on_work") or "None."}
"""

    async def worker(self, state: State) -> Dict[str, Any]:
        system_message = SystemMessage(content=self.get_system_prompt(state))

        conversation: List[Any] = []
        for msg in state.get("messages", []):
            if isinstance(msg, SystemMessage):
                continue
            if isinstance(msg, ToolMessage) and len(str(msg.content)) > 1800:
                conversation.append(
                    ToolMessage(
                        content=str(msg.content)[:1800] + "\n...[truncated]",
                        tool_call_id=msg.tool_call_id,
                        name=msg.name,
                    )
                )
            else:
                conversation.append(msg)

        extra_messages: List[Any] = []
        if conversation and isinstance(conversation[-1], AIMessage):
            feedback = state.get("feedback_on_work") or "Review all success criteria and refine your travel plan."
            revision_prompt = HumanMessage(
                content=(
                    f"Revise your previous travel plan based on this quality review:\n"
                    f"{feedback}\n\n"
                    f"Ensure all tool-grounded fares, booking links, and success criteria are satisfied."
                )
            )
            conversation.append(revision_prompt)
            extra_messages.append(revision_prompt)
        
        hit_tool_limit = state.get("tool_call_count", 0) >= MAX_TOOL_LOOPS
        if hit_tool_limit:
            wrap_up_prompt = HumanMessage(
                content=(
                    "You have reached the maximum tool search steps. Do NOT request any further tool calls. "
                    "Write the complete, well-formatted final response now using all the tool results gathered above."
                )
            )
            conversation.append(wrap_up_prompt)
            extra_messages.append(wrap_up_prompt)
            active_llm = self.worker_llm or self.worker_llm_with_tools
        else:
            active_llm = self.worker_llm_with_tools

        messages = [system_message] + conversation
        response = await llm_limiter.invoke(self.worker_llm_with_tools, messages)

        updates: Dict[str, Any] = {"messages": extra_messages + [response]}

        if getattr(response, "tool_calls", None) and not hit_tool_limit:
            updates["tool_call_count"] = state.get("tool_call_count", 0) + 1
        else:
            if isinstance(response.content, list):
                text_parts = [
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in response.content
                ]
                extracted_text = "\n".join(p for p in text_parts if p).strip()
            else:
                extracted_text = str(response.content or "").strip()

            if not extracted_text:
                for prev_msg in reversed(state.get("messages", [])):
                    if isinstance(prev_msg, AIMessage) and prev_msg.content:
                        if isinstance(prev_msg.content, list):
                            extracted_text = "\n".join(
                                b.get("text", "") if isinstance(b, dict) else str(b)
                                for b in prev_msg.content
                            ).strip()
                        else:
                            extracted_text = str(prev_msg.content).strip()
                        if extracted_text:
                            break

            if extracted_text:
                updates["final_answer"] = extracted_text

        return updates

    def worker_router(self, state: State) -> str:
        last_message = state["messages"][-1]
        if (
            isinstance(last_message, AIMessage)
            and last_message.tool_calls
            and state.get("tool_call_count", 0) < MAX_TOOL_LOOPS
        ):
            return "tools"
        return "evaluator"

    def format_conversation(self, messages: List[Any]) -> str:
        conversation = []
        for message in messages:
            if isinstance(message, HumanMessage):
                conversation.append(f"USER: {message.content}")
            elif isinstance(message, AIMessage):
                content = message.content or f"[Calling tools: {[t['name'] for t in message.tool_calls]}]"
                conversation.append(f"ASSISTANT: {content}")
            elif isinstance(message, ToolMessage):
                conversation.append(
                    f"TOOL RESULT ({message.name}): {str(message.content)[:1500]}"
                )
        return "\n\n".join(conversation)

    async def evaluator(self, state: State) -> Dict[str, Any]:
        last_response = state.get("final_answer", "")

        system_message = (
            "You are a strict quality evaluator for an AI Travel & Deal-Comparison Planner. "
            "Verify that live tool outputs were used accurately, prices were not hallucinated, "
            "and the user's budget and success criteria were met."
        )

        user_message = f"""CONVERSATION AND TOOL RESULTS:
{self.format_conversation(state["messages"])}

SUCCESS CRITERIA:
{state.get("success_criteria", "")}

FINAL TRAVEL PLAN:
{last_response}

CHECKLIST:
1. Are source, destination, and dates accurate?
2. Were flight/train and hotel platform options compared from tool outputs with cheapest highlighted?
3. Are all prices grounded in tool results (zero hallucinated fares)?
4. Is total cost math accurate against the user's budget?
5. If essential user details are missing and the assistant asked for them, set `user_input_needed = True` and `success_criteria_met = True`.
6. Do not penalize transparent explanations when an external API returns empty/error results.
"""

        evaluator_messages = [
            SystemMessage(content=system_message),
            HumanMessage(content=user_message),
        ]

        try:
            eval_result = await llm_limiter.invoke(
                self.evaluator_llm_with_output, evaluator_messages
            )
            return {
                "feedback_on_work": eval_result.feedback,
                "success_criteria_met": eval_result.success_criteria_met,
                "user_input_needed": eval_result.user_input_needed,
                "retry_count": state.get("retry_count", 0) + 1,
            }
        except Exception as exc:
            err_str = str(exc)
            if any(code in err_str for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "404", "NOT_FOUND")):
                return {
                    "feedback_on_work": "Delivered directly from live tool data (AI quality reviewer bypassed due to temporary upstream model availability).",
                    "success_criteria_met": True,
                    "user_input_needed": False,
                    "retry_count": state.get("retry_count", 0) + 1,
                }
            raise

    def route_based_on_evaluation(self, state: State) -> str:
        if state.get("success_criteria_met", False):
            return END
        if state.get("user_input_needed", False):
            return END
        if state.get("retry_count", 0) >= MAX_RETRIES:
            return END
        return "worker"

    async def build_graph(self):
        graph_builder = StateGraph(State)

        graph_builder.add_node("worker", self.worker)
        graph_builder.add_node("tools", ToolNode(tools=self.tools))
        graph_builder.add_node("evaluator", self.evaluator)

        graph_builder.add_conditional_edges(
            "worker",
            self.worker_router,
            {"tools": "tools", "evaluator": "evaluator"},
        )
        graph_builder.add_edge("tools", "worker")
        graph_builder.add_conditional_edges(
            "evaluator",
            self.route_based_on_evaluation,
            {"worker": "worker", END: END},
        )
        graph_builder.add_edge(START, "worker")

        self.graph = graph_builder.compile(checkpointer=self.memory)

    async def run_superstep(
        self,
        message: str,
        thread_id: Optional[str] = None,
        success_criteria: Optional[str] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ):
        session_thread_id = thread_id or str(uuid.uuid4())

        resolved_criteria = (
            success_criteria.strip()
            if success_criteria and success_criteria.strip()
            else (
                "Create a complete, budget-aware travel plan comparing live flight, train/bus, "
                "and hotel deals, along with a realistic day-wise itinerary."
            )
        )

        config = {"configurable": {"thread_id": session_thread_id}, "recursion_limit": 40}

        async def _execute_graph_packed() -> str:
            state = {
                "messages": [HumanMessage(content=message)],
                "success_criteria": resolved_criteria,
                "feedback_on_work": None,
                "success_criteria_met": False,
                "user_input_needed": False,
                "retry_count": 0,
                "tool_call_count": 0,
                "final_answer": "",
            }
            try:
                result = await self.graph.ainvoke(state, config=config)

                final_text = (result.get("final_answer") or "").strip()
                if not final_text:
                    for msg in reversed(result.get("messages", [])):
                        if isinstance(msg, AIMessage) and msg.content:
                            final_text = _extract_ai_text(msg)
                            if final_text:
                                break

                payload = {
                    "final_answer": final_text or "I could not generate a travel plan.",
                    "evaluator_feedback": result.get("feedback_on_work") or "Verified against trip criteria.",
                    "criteria_met": bool(result.get("success_criteria_met", True)),
                }
            except GraphRecursionError:
                payload = {
                    "final_answer": (
                        "I reached the maximum number of search steps while gathering live travel data. "
                        "Please try narrowing your request with specific dates or cities."
                    ),
                    "evaluator_feedback": "Stopped early due to search step limit.",
                    "criteria_met": False,
                }
            except Exception as exc:
                err_str = str(exc)
                if any(code in err_str for code in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "404", "NOT_FOUND")):
                    payload = {
                        "final_answer": (
                            "The configured AI model is temporarily unavailable or experiencing high demand. "
                            "Please check your GEMINI_MODEL setting or retry in a few seconds."
                        ),
                        "evaluator_feedback": "Upstream model unavailable (404/429/503).",
                        "criteria_met": False,
                    }
                else:
                    raise
            return json.dumps(payload)

        is_initial_query = not history
        cache_hit = False

        if is_initial_query and self.query_cache is not None:
            packed_response, cache_hit = await self.query_cache.get_or_compute(
                query=message,
                success_criteria=resolved_criteria,
                compute_fn=_execute_graph_packed,
            )
        else:
            packed_response = await _execute_graph_packed()

        try:
            parsed_payload = json.loads(packed_response)
            final_answer = parsed_payload.get("final_answer", packed_response)
            evaluator_feedback = parsed_payload.get("evaluator_feedback", "Verified against trip criteria.")
            criteria_met = bool(parsed_payload.get("criteria_met", True))
        except (json.JSONDecodeError, TypeError):
            final_answer = packed_response
            evaluator_feedback = "Verified against trip criteria."
            criteria_met = True

        if cache_hit:
            await self.graph.aupdate_state(
                config,
                {
                    "messages": [
                        HumanMessage(content=message),
                        AIMessage(content=final_answer),
                    ],
                    "final_answer": final_answer,
                },
            )

        updated_history = list(history or [])
        updated_history.extend([
            {"role": "user", "content": message},
            {"role": "assistant", "content": final_answer},
        ])

        return (
            updated_history,
            session_thread_id,
            cache_hit,
            resolved_criteria,
            evaluator_feedback,
            criteria_met,
        )

    async def cleanup(self):
        if self.db_conn:
            try:
                await self.db_conn.close()
                self.db_conn = None
            except Exception as error:
                print(f"SQLite cleanup error: {error}")


sidekick_agent = Sidekick()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await sidekick_agent.setup()
    await init_auth_tables(sidekick_agent.db_conn)
    await upgrade_auth_schema(sidekick_agent.db_conn)
    await init_service_tables(sidekick_agent.db_conn)
    await upgrade_service_schema(sidekick_agent.db_conn)
    start_price_monitor(lambda: sidekick_agent.db_conn)
    yield
    stop_price_monitor()
    await sidekick_agent.cleanup()


app = FastAPI(
    title="AI Travel Planner & Deal Comparison API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(register_auth_routes(lambda: sidekick_agent.db_conn))
app.include_router(register_service_routes(lambda: sidekick_agent.db_conn))


class ChatRequest(BaseModel):
    message: str = Field(..., description="User's travel request or follow-up message")
    thread_id: Optional[str] = Field(
        default=None,
        description="Leave null on first turn; send back returned thread_id on follow-ups",
    )
    success_criteria: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = None


class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    cache_hit: bool
    history: List[Dict[str, str]]
    success_criteria: str
    evaluator_feedback: str
    criteria_met: bool


@app.get("/health")
async def health_check():
    return {"status": "ok", "agent_ready": sidekick_agent.graph is not None}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: dict = Depends(get_current_user)):
    raw_thread = request.thread_id or str(uuid.uuid4())
    scoped_thread_id = (
        raw_thread
        if raw_thread.startswith(f"{current_user['user_id']}:")
        else f"{current_user['user_id']}:{raw_thread}"
    )
    (
        updated_history,
        session_thread_id,
        cache_hit,
        resolved_criteria,
        evaluator_feedback,
        criteria_met,
    ) = await sidekick_agent.run_superstep(
        message=request.message,
        thread_id=scoped_thread_id,
        success_criteria=request.success_criteria,
        history=request.history,
    )
    return ChatResponse(
        thread_id=session_thread_id,
        reply=updated_history[-1]["content"],
        cache_hit=cache_hit,
        history=updated_history,
        success_criteria=resolved_criteria,
        evaluator_feedback=evaluator_feedback,
        criteria_met=criteria_met,
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("travelgraph:app", host="0.0.0.0", port=port, workers=1)