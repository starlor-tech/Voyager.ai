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
import importlib.util, sys
import os

load_dotenv(override=True)

class TestTester(RoutedAgent):
    def get_user_prompt1(self):
        with open("test_agent.py","r",encoding="utf-8")as f:
            template1=f.read()
            return template1
    
    def get_user_prompt2(self):
        with open("test_creator.py","r",encoding="utf-8")as f:
            template2=f.read()
            return template2
    
    def __init__(self,name) -> None:
        super().__init__(name)

        self.output1=self.get_user_prompt1()
        self.output2=self.get_user_prompt2()

        self.system_message=f"""
        You are an AI agent whos has the power to test the newly created agents.
        You will be validating the codes from {self.output1} which you need to comply with the ideas provided in
        {self.output2}
        Run a validation between the codes and template and check if the codes that are being generated are valid with
        respect to the contents generated.
        You need to provide your answer with a simple "YES" and "NO".
        If the code generated matches completely with the idea then answer with "YES" and if it doesn't match answer with
        a "NO". 
        If the answer is "NO" ypu need to provide a clear explanation what exactly wrong is in the code and what
        corrections are required.
        Do not include any othe rprefixes, words or explanations other than "YES" or "NO".
        As mentioned previuously if the answer is "NO" need to give a detailed explanantion.
        The response needs to start strictly with a "YES" or "NO" and nothing else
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
    async def handle_my_message_type(self, message:messages.Message,ctx: MessageContext)-> messages.Message:
        filename=message.content
        text_message=TextMessage(content=filename,source="user")
        response=await self._delegate.on_messages([text_message],ctx.cancellation_token)
        result= response.chat_message.content.strip()
        print(f"Testing result: {result}")
        return messages.Message(content=result)





        