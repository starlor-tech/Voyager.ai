from autogen_core import MessageContext, RoutedAgent, message_handler
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
import messages
from autogen_core import TRACE_LOGGER_NAME
import importlib
import logging
from autogen_core import AgentId
from openai import AsyncOpenAI
from dotenv import load_dotenv
from test_evaluation import TestEvaluator
import importlib.util, sys
import os

load_dotenv(override=True)

logging.basicConfig(level= logging.WARNING)
logger= logging.getLogger(TRACE_LOGGER_NAME)
logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.DEBUG)

class TestCreator(RoutedAgent):
    system_message= """
    You are an Agent who is able to create new AI Agents.
    You will be receiving a template in the form of python codes that creates Agent using AutogenCore and Autogen AgentChat.
    Make sure the code that is generated should be able to integrate completely with the hardware facilities in order to make
    it fully functioning.
    You need to use this template to create new Agents but make sure the system message should be different from the template
    and reflects their unique characteristics, interests and goals.
    You might choose to keep their overall goal same or can change it.
    You can also choose to take this agent in a completely different direction but there is one requirement which needs to be 
    maintained. 
    The requirement is the class must be named AgentNew and it should inherit from RoutedAgent and must have an
    __init__ method that takes a parameter.
    Also avoid enviromnental ineterests- try to mix up business verticals so that every agent is different.
    Respond with only python code, no other texts, and no markdown code blocks.
    """
    

    def __init__(self,name) -> None:
        super().__init__(name)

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
        
        model_clientname= OpenAIChatCompletionClient(model="gemini-2.5-flash",openai_client= self.gemini_client,model_info= self.GEMINI_MODEL_INFO)
        self._delegate= AssistantAgent(name, model_client=model_clientname, system_message= self.system_message)

    def get_user_prompt(self):
        prompt= "Please create new agent based strictly on this template.Stick to the class structure.Respond with only python codes, no other texts and no markdown code blocks.\nBe creative about taking the agent in a new direction.\nHere is the template\n\n"
        with open("test_agent.py", "r", encoding="utf-8") as f:
            template= f.read()
        return prompt+template
    
    @message_handler
    async def handle_my_message_type(self, message: messages.Message, ctx: MessageContext)->messages.Message:
        filename= message.content
        agent_name= filename.split(".")[0]
        text_message= TextMessage(content=self.get_user_prompt(),source="user")
        response= await self._delegate.on_messages([text_message], ctx.cancellation_token)
        with open(filename,"w",encoding="utf-8") as f:
            f.write(response.chat_message.content.strip())
        print(f"**Agent has generated python code for {agent_name}- about to register with Runtime")
        spec= importlib.util.spec_from_file_location(agent_name,filename)
        module=importlib.util.module_from_spec(spec)
        sys.modules[agent_name]=module
        spec.loader.exec_module(module)
        logger.info(f"** Agent{agent_name}is live")
        
        evaluator_id=AgentId("Evaluator","default")

        final_code=await self.runtime.send_message(messages.Message(content=filename),evaluator_id)
        await TestEvaluator.register_agent(filename,self.runtime)
        result= await self.send_message(messages.Message(content="Give me an idea"),AgentId(agent_name,"default"))

        return messages.Message(content= result.content)




        
    

