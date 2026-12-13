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
from testingtools2 import playwright_tools, other_tools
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
    final_answer: Optional[str]
    final_feedback: Optional[str]

class EvaluatorOutput(BaseModel):
    feedback: str=Field(description="What is the feedback on assistant's response")
    success_criteria_met: bool=Field(description="Whether the success criteria has been met")
    user_input_needed: bool=Field(
        description="True if more input is required from the user,or clarification,or the assistant is stuck"
    )

class testing_execution:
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
        checker_llm=ChatGoogleGenerativeAI(model="gemini-2.5-flash")
        self.checker_llm_with_output=checker_llm.with_structured_output(EvaluatorOutput)
        await self.build_graph()
    
    def extract_text(self, content):
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "\n".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict)
            )
        return str(content)

    def worker(self, state: State)-> Dict[str,Any]:
        sandbox = "./sandbox" 
        system_message= f"""You are aa helpful assistant that can use tools to finish a task.
        You keep working on the task until you have a question or complete clarification from the user or the success
        criteria has been met.
        You have been provided with a lot of tools for your help, including tools to browse the internet,naavigting and
        retrieving web pages.
        The tools that you have been provided with has the power not only to browse and
        navigate pages but also able to access webpages. Lets say if user is asking to play
        any music on youtube go the youtube web page search for that song and then play the
        first song that you are getting relevant to the search.
        Also do the same if user wants to search something in google take the input search
        in google and provide with the proper search results.
        Also you have tool with the help of which you can save any file in the {sandbox}
        directory that has been created already.
        You have the complete authorization to download files navigate browse and even 
        control web pages.
        Make sure whatever downloads you are doing it is being done in {sandbox} directory.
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
        text = self.extract_text(response.content)

        return{
            "messages": [response],
            "final_answer": text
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
        last_response = state.get("final_answer", "")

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

        The Assisstant has access to tools to read and write files also.
        ALong with that it has tools to browse,navigate and even control web searches and web pages.
        If Assisstant says they have written the file then assume that the work is completed.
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
            "messages": [AIMessage(content=f"Evaluator Feedback on this answer: {eval_result.feedback}")],
            "feedback_on_work": eval_result.feedback,
            "success_criteria_met": eval_result.success_criteria_met,
            "user_input_needed": eval_result.user_input_needed,
            "final_feedback": eval_result.feedback
        }

        return new_state
    
    def route_based_on_evaluation(self, state:State)->str:
        if state["success_criteria_met"] or state["user_input_needed"]:
           return "checker"
        else:
            return "worker"
    
    def checker(self, state: State)->State:
        eval_feedback = state.get("final_feedback", "")

        system_message=f"""You are a checker whose work is to check if the work
        has been evaluated properly by the Assistant or not.
        Assess the last response from the Assistant based on the given criteria.
        Response with your feedback and with your decision if the evaluation has been
        properly done based on the success criteria or a re evaluation si being required.
        """

        user_message=f"""You are a checker who will be checking the evaluation result
        that has been provided based on the latest conversation between user and Assistant.
    
        The entire conversation with the assistant, with the user's original request and all replies, is:
        {self.format_conversation(state['messages'])}
    
        The success criteria for this assignment is:
        {state['success_criteria']}

        And the final evaluation from the Assistant that you will be checking is:
        {eval_feedback}

        Response with your feedback and decide if the evaluation that has been provided
        matches with the success criteria or not.
        If the evaluation according to you is not appropraite enough then ask the
        Assistant to retry once again with the outcome and if the result is still the same
        ask the Assistant to have some more inputs from the user for further clarification
        on the task provided.
        """

        checker_messages = [
            SystemMessage(content=system_message),
            HumanMessage(content=user_message),
        ]
        checker_result= self.checker_llm_with_output.invoke(checker_messages)
        new_state = {
            "messages": [AIMessage(content=f"Checker Feedback on this answer: {checker_result.feedback}")],
            "feedback_on_work": checker_result.feedback,
            "success_criteria_met": checker_result.success_criteria_met,
            "user_input_needed": checker_result.user_input_needed,
            "final_feedback": checker_result.feedback
            
        }
        return new_state
    
    def route_based_on_checking(self, state:State)->str:
        if state["success_criteria_met"] or state["user_input_needed"]:
           return "END"
        else:
            return "evaluator"
        
    async def build_graph(self):
        graph_builder= StateGraph(State)

        graph_builder.add_node("worker",self.worker)
        graph_builder.add_node("tools",ToolNode(tools=self.tools))
        graph_builder.add_node("evaluator",self.evaluator)
        graph_builder.add_node("checker",self.checker)

        graph_builder.add_conditional_edges("worker",self.worker_router,{"tools":"tools","evaluator":"evaluator"})
        graph_builder.add_edge("tools","worker")
        graph_builder.add_conditional_edges("evaluator",self.route_based_on_evaluation,{"worker":"worker","checker":"checker"})
        graph_builder.add_conditional_edges("checker",self.route_based_on_checking,{"evaluator":"evaluator","END": END})
        graph_builder.add_edge(START,"worker")

        self.graph=graph_builder.compile(checkpointer=self.memory)
    
    async def run_superstep(self,message,success_criteria,history):
        config = {"configurable": {"thread_id": self.sidekick_id}}

        state={
            "messages":[HumanMessage(content=message)],
            "success_criteria": success_criteria or "The answer should be clear and accurate",
            "feedback_on_work": None,
            "success_criteria_met": False,
            "user_input_needed": False,
            "final_answer": None,
            "final_feedback": None
        }

        result=await self.graph.ainvoke(state,config=config)
        
        worker_reply = result.get("final_answer", "No response generated")
        final_feedback = result.get("final_feedback", "No feedback")

        return {
        "answer": worker_reply,
        "feedback": final_feedback
    }
    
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

    

    
