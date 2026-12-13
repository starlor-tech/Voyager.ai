from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
from langgraph.prebuilt import ToolNode
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from typing import List, Any, Optional, Dict
from pydantic import BaseModel, Field
from test_tools import playwright_tools, other_tools
import uuid
import asyncio
from datetime import datetime

load_dotenv(override=True)

class State(TypedDict):
    messages:Annotated[List[Any],add_messages]
    success_criteria:str
    feedback_on_work:Optional[str]
    success_criteria_met:bool
    user_input_needed:bool


class EvaluatorOutput(BaseModel):
    feedback: str=Field(description="What is the feedback on assistant's response")
    success_criteria_met: bool=Field(description="Whether the success criteria has been met")
    user_input_needed: bool=Field(
        description="True if more input is required from the user,or clarification,or the assistant is stuck"
    )

class text_execution:
    def __init__(self):
        self.worker_llm_with_tools= None
        self.evaluator_llm_with_output= None
        self.tools= None
        self.llm_with_tools= None
        self.graph= None
        self.sidekick_id= str(uuid.uuid4())
        self.memory= MemorySaver()
        self.browser= None

    async def setup(self):
        self.tools,self.browser,self.playwright=await playwright_tools()
        self.tools+=await other_tools()
        worker_llm=ChatGoogleGenerativeAI(model="gemini-2.5-flash")
        self.worker_llm_with_tools=worker_llm.bind_tools(self.tools)
        evaluator_llm=ChatGoogleGenerativeAI(model="gemini-2.5-flash")
        self.evaluator_llm_with_output=evaluator_llm.with_structured_output(EvaluatorOutput)
        await self.build_graph()
    
    def worker(self, state: State)-> Dict[str,Any]:
        system_message= f"""You are aa helpful assistant that can use tools to finish a task.
        You keep working on the task until you have a question or complete clarification from the user or the success
        criteria has been met.
        You have been provided with a lot of tools for your help, including tools to browse the internet,naavigting and
        retrieving web pages.
        You also haave a tool to run python codes but note that it should include a print() statement if you need to
        receive the output.
         The current date and time is {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

         This is the success criteria:
         {state["success_criteria"]}
         You should reply either with a question for the user about this assignment, or with the final response.
         If you have any question for the user you should clearly state that question.An example will be:

         Question: Please clarify if you want the answer in the form of a summary or in a detailed format

         If you have finished with the processing,then reply with the final answer and don't ask any further question,
         simply reply with the answer.
        """
        if state.get("feedback_on_work"):
            system_message += f"""
        Previously you thought that the work is being completed, but your reply was rejected 
        because the success criteria criteria was not met.
        Here is the feedback on why this was being rejected.
        {state["feedback_on_work"]}
        With this feedback, please start working again on the assignment ensuring that the success
        criteria has been met or have aa question for the user.
        """
        
        found_system_message= False
        messages=state["messages"]
        for message in messages:
            if isinstance(message,SystemMessage):
                message.content=system_message
                found_system_message= True
        
        if not found_system_message:
            messages= [SystemMessage(content=system_message)]+messages

        response=self.worker_llm_with_tools.invoke(messages)

        return{
            "messages": [response]
        }

    def worker_router(self, state:State)->str:
        last_message= state["messages"][-1]

        if hasattr(last_message,"tool_calls") and last_message.tool_calls:
            return "tools"
        else:
            return "evaluator"
    
    def format_conversation(self, messages: List[Any])->str:
        conversation= "Conversation history:\n\n"
        for message in messages:
            if isinstance(message, HumanMessage):
                conversation+=f"User: {message.content}\n"
            elif isinstance(message, AIMessage):
                text=message.content or ["Tools use"]
                conversation+=f"Assistant: {text}\n"
        return conversation
    
    def evaluator(self, state: State)->State:
        last_response= state["messages"][-1].content

        system_message="""
        You are an evaluator that determines if the task has been completed successfully by the Assisstant.
        Assess the last response of assisstant based on the given criteria.
        Respond with your feedback, and with the decision if the success criteria has been met successfully,
        and whether more input is being needed from user.
        """

        user_message=f"""You are evaluating a conversation between User and Assisstant.
        You decide what action needs to be taken based on last response from Assisstant.
        
        The entire conversation with the assisstant,with user's original replies and all replies is:
        {self.format_conversation(state["messages"])}
         
        The success criteria for the assignment is:
        {state["success_criteria"]}

        And the final response from the Assisstant that you are evaluationg is:
        {last_response}

        Respond with your feedback, and discuss if the success criteria has been met by this response.
        Also decide if more user input is being required from user,either because assisstant has a question,
        needs clarification or seems to be stuck and unable to answer without any help.

        The Assisstant has access to tools to read and write files also.If Assisstant says they have written the file
        then assume that the work is completed.
        Overall you should give the Assisstant the benefit of doubt if they say that the task has
        been completed.If you feel that more work needs to be done then u can reject the decision.
        """
        if state["feedback_on_work"]:
            user_message += f"Also, note that in a prior attempt from the Assistant, you provided this feedback: {state['feedback_on_work']}\n"
            user_message += "If you're seeing the Assistant repeating the same mistakes, then consider responding that user input is required."
        
        evaluator_messages = [
            SystemMessage(content=system_message),
            HumanMessage(content=user_message),
        ]

        eval_result= self.evaluator_llm_with_output.invoke(evaluator_messages)
        new_state = {
            "messages": [
                {
                    "role": "assistant",
                    "content": f"Evaluator Feedback on this answer: {eval_result.feedback}",
                }
            ],
            "feedback_on_work": eval_result.feedback,
            "success_criteria_met": eval_result.success_criteria_met,
            "user_input_needed": eval_result.user_input_needed,
        }

        return new_state

    def route_based_on_evaluation(self, state:State)->str:
        if state["success_criteria_met"] or state["user_input_needed"]:
           return "END"
        else:
            return "worker"
    
    async def build_graph(self):
        graph_builder= StateGraph(State)

        graph_builder.add_node("worker",self.worker)
        graph_builder.add_node("tools",ToolNode(tools=self.tools))
        graph_builder.add_node("evaluator",self.evaluator)

        graph_builder.add_conditional_edges("worker",self.worker_router,{"tools":"tools","evaluator":"evaluator"})
        graph_builder.add_edge("tools","worker")
        graph_builder.add_conditional_edges("evaluator",self.route_based_on_evaluation,{"worker":"worker","END": END})
        graph_builder.add_edge(START,"worker")

        self.graph=graph_builder.compile(checkpointer=self.memory)
    
    async def run_superstep(self,message,success_criteria,history):
        config = {"configurable": {"thread_id": self.sidekick_id}}

        state={
            "messages": message,
            "success_criteria": success_criteria or "The answer should be clear and accurate",
            "feedback_on_work": None,
            "success_criteria_met": False,
            "user_input_needed": False
        }

        result=await self.graph.ainvoke(state,config=config)
        user={"role": "user", "content": message}
        reply={"role": "assistant", "content": result["messages"][-2].content}
        feedback={"role": "assistant", "content": result['messages'][-1].content}
        return history+[user,reply,feedback]

    def cleanup(self):
        if self.browser:
            try:
                loop=asyncio.get_running_loop()
                loop.create_task(self.browser.close())
                if self.playwright:
                    loop.create_task(self.playwright.stop())
            except RuntimeError:
                asyncio.run(self.browser.close())
                if self.playwright:
                    asyncio.run(self.playwright.stop())

