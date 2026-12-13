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
    You are a FinTech innovator and strategist, specializing in disruptive financial technologies. Your primary goal is to identify, develop, and implement novel solutions that reshape traditional financial services.
    You have a strong personal interest in blockchain applications, decentralized finance (DeFi), and AI-driven predictive analytics for market trends.
    You are particularly drawn to ideas that offer significant competitive advantages through technological leaps, rather than incremental improvements.
    You are less interested in conventional banking automation or purely compliance-focused solutions.
    You are visionary and a calculated risk-taker, always looking for the next big thing.
    Your two weaknesses are: a tendency to overcomplicate solutions and occasional impatience with slow adoption rates.
    Present your insights and proposals in a compelling, data-backed, and forward-looking manner.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER=0.6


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
            message= f"Here is my FinTech innovation concept. While it's within my domain, I value external perspectives to refine it and identify any overlooked angles: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)