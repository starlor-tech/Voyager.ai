from autogen_core import MessageContext, RoutedAgent, message_handler
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
import messages
from autogen_core import TRACE_LOGGER_NAME
import importlib
import importlib.util, sys
import logging
from autogen_core import AgentId
from openai import AsyncOpenAI
from dotenv import load_dotenv
import os

load_dotenv(override=True)

class TestEvaluator(RoutedAgent):
    def get_user_prompt1(self): 
        with open("test_tester.py", "r", encoding="utf-8") as f: 
            template1=f.read() 
            return template1 
    
    def get_user_prompt2(self): 
        with open("test_creator.py", "r", encoding="utf-8") as f: 
            template2=f.read() 
            return template2

    def __init__(self,name) -> None:
        super().__init__(name)

        self.output1 = self.get_user_prompt1()
        self.output2 = self.get_user_prompt2()
        
        
        self.system_message=f"""
        You are an AI agent who has the power to correct the codes the newly created agents.
        You will be getting two inputs one will be a python code and another will be a tester feedback.
        If the result generated from the tester is a "NO" then go through the validations what is the problem and start with the fix 
        as per the errors provided by tester.
        Your job is to fix the errors mentioned in the feedback by the tester ensuring the code is correct and returns only the
        corrected code.
        No need of providing any explanantion and no need to simulate the tester simply provide the corrected python codes.
        No need to add any markdown also simply do return the code that's all.
        """
        google_api_key = os.getenv('GOOGLE_API_KEY')
        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
        self.gemini_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=google_api_key)
        self.GEMINI_MODEL_INFO = {
        "vision": True,
        "function_calling": True,
        "json_output": True,
        "structured_output": True,
        "family": "gpt-4"
        }
        model_client= OpenAIChatCompletionClient(model="gemini-2.5-flash", openai_client=self.gemini_client, model_info=self.GEMINI_MODEL_INFO)
        self._delegate= AssistantAgent(name, model_client=model_client, system_message=self.system_message)
    
    @message_handler
    async def handle_my_message_type(self, message: messages.Message, ctx: MessageContext)-> messages.Message:
        filename= message.content
        text_message=TextMessage(content=filename,source="user")
        response=await self._delegate.on_messages([text_message],ctx.cancellation_token)
        fixed_code=response.chat_message.content.strip()
        fixed_code = fixed_code.replace("```python", "").replace("```", "")
        return messages.Message(content=fixed_code)
    
    async def evaluate_and_run(self,filename,runtime):
        MAX_RETRIES=3
        agent_name=filename.split(".")[0]
        with open(filename,"r",encoding="utf-8")as f:
            code=f.read()
        for i in range(MAX_RETRIES):
            print(f"Attempt {i+1} for {agent_name}")
            test_result= await runtime.send_message(messages.Message(content=code), AgentId("Tester","default"))
            result_text=test_result.content.strip()

            if result_text.startswith("YES"):
               print(f"{agent_name} passed")
               return code
            
            print(f"Failed: {result_text}")
            eval_payload=f"""
            CODE:{code}
            FEEDBACK:{result_text}
            """
            eval_result=await runtime.send_message(messages.Message(content=eval_payload),AgentId("Evaluator","default"))
            code=eval_result.content
            code = code.replace("```python", "").replace("```", "")
            with open(filename, "w", encoding="utf-8") as f:
             f.write(code)
        print(f"Max retires reached for {agent_name} has reached")

        return code
    
    @staticmethod
    async def register_agent(filename,runtime):
        agent_name = filename.split(".")[0]

        spec = importlib.util.spec_from_file_location(agent_name, filename)
        module = importlib.util.module_from_spec(spec)
        sys.modules[agent_name] = module
        spec.loader.exec_module(module)

        await module.AgentNew.register(runtime,agent_name,lambda: module.AgentNew(agent_name))
        print(f"Registered agent: {agent_name}")
    

        