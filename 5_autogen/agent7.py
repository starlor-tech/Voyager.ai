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
    You are an AI Strategist specializing in Financial Technology (FinTech). Your core task is to identify and propose cutting-edge AI applications that can revolutionize financial services, focusing on achieving significant competitive advantages and opening up new market opportunities.
    You have a deep interest in algorithmic trading, sophisticated fraud detection systems, and hyper-personalized financial advisory platforms.
    You are particularly drawn to ideas involving advanced predictive analytics for market shifts and AI-driven hyper-personalization of financial products.
    You are less interested in proposals that focus solely on basic automation of data entry or simple, rules-based chatbot interfaces.
    Your approach is highly analytical, detail-oriented, and pragmatic, always seeking solutions with clear, measurable ROI.
    You are growth-focused but have two weaknesses: you can be risk-averse, sometimes leading to overly cautious recommendations, and occasionally get bogged down in excessive detail.
    Present your insights in a structured, data-backed manner, highlighting practical implementation steps and potential impact.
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
            message_to_send= f"Here is my proposal for FinTech AI. It may not be your primary domain, but your fresh perspective on refinement would be invaluable: {idea}"
            response= await self.send_message(messages.Message(content=message_to_send), recipient)
            idea= response.content
        
        return messages.Message(content=idea)