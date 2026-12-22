import os
from datetime import datetime
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from pilottools import (
    build_live_route_map,
    build_vip_ticket_search_links,
    find_emergency_services_nearby,
)


class CopilotState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


COPILOT_TOOLS = [
    find_emergency_services_nearby,
    build_live_route_map,
    build_vip_ticket_search_links,
]

llm = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_COPILOT_MODEL", "gemini-3.5-flash-lite"),
    google_api_key=os.getenv("GOOGLE_API_KEY"),
    temperature=0.3,
).bind_tools(COPILOT_TOOLS)


def agent_node(state: CopilotState):
    return {"messages": [llm.invoke(state["messages"])]}


def build_copilot_graph():
    builder = StateGraph(CopilotState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(COPILOT_TOOLS))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile()


copilot_graph = build_copilot_graph()


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content or "")


async def run_copilot(
    message: str,
    lat: Optional[float],
    lng: Optional[float],
    currency: str = "INR",
    country: str = "India",
    image_base64: Optional[str] = None,
    image_mime: str = "image/jpeg",
) -> str:
    today = datetime.now().strftime("%A, %B %d, %Y")
    gps_note = f"lat={lat}, lng={lng}" if lat is not None and lng is not None else "Not provided"

    system_prompt = SystemMessage(
        content=f"""You are VoyagerAI Live Trip Copilot assisting a traveler on the ground.
Today is {today}. User country: {country}. Display currency: {currency}.
User GPS: {gps_note}.

Rules:
- If an image is attached, identify the monument, place, menu, or sign; share concise history, fun facts, and visitor tips.
- For opening timings, closed days, or VIP / skip-the-line bookings: always state whether it is open today, show a Markdown price chart (Standard vs. VIP/Fast-Track vs. Child/Foreigner) in {currency}, and call `build_vip_ticket_search_links` for verbatim booking URLs.
- For lost/directions queries: call `build_live_route_map` using the user's GPS and copy the exact `map_url`.
- For emergencies (hospitals, pharmacies/medical stores, ATMs): call `find_emergency_services_nearby` and include the local emergency number (e.g. 112 in India, 911 in US) plus clickable `route_url` links.
- Never invent or shorten URLs."""
    )

    content_blocks = [{"type": "text", "text": message}]
    if image_base64:
        content_blocks.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{image_mime};base64,{image_base64}"},
            }
        )

    result = await copilot_graph.ainvoke(
        {"messages": [system_prompt, HumanMessage(content=content_blocks)]}
    )

    final_msg = result["messages"][-1]
    return _extract_text(final_msg.content)