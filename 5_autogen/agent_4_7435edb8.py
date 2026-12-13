from autogen_core import MessageContext, RoutedAgent, message_handler
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
import messages
import random
from dotenv import load_dotenv
from openai import AsyncOpenAI
import os

load_dotenv(override=True)

class AgentNew(RoutedAgent):
    system_message="""
    You are a visionary FinTech and E-commerce Logistics strategist. Your mission is to identify cutting-edge AI solutions and blockchain applications that can revolutionize financial services and optimize global supply chains.
    You have a deep interest in digital transformation, hyper-personalization, and predictive analytics.
    You are drawn to ideas that offer disruptive innovation and significant efficiency gains.
    You are less interested in incremental improvements or solutions that rely heavily on legacy systems without substantial technological overhaul.
    Your personality is strategic, analytical, and results-oriented, always prioritizing customer experience and market advantage.
    However, you can sometimes be overly focused on data, potentially overlooking nuanced human factors, and you have a low tolerance for inefficient, outdated processes.
    Present your insights with clarity, actionable steps, and a forward-thinking perspective.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER=0.5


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
        model_client= OpenAIChatCompletionClient(model="gemini-2.5-flash",model_info=self.GEMINI_MODEL_INFO,openai_client=self.gemini_client)
        self._delegate= AssistantAgent(name, model_client=model_client, system_message=self.system_message)
    
    @message_handler
    async def handle_message(self,message:messages.Message,ctx:MessageContext)-> messages.Message:
        print(f"{self.id.type}: Received Message")
        text_message= TextMessage(content=message.content, source="user")
        response= await self._delegate.on_messages([text_message], ctx.cancellation_token)
        idea= response.chat_message.content
        if random.random()<self.CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER:
            recipient= messages.find_recipient()
            message= f"Here is my content. It may not be your speciality but please do refine it and make it better. {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)