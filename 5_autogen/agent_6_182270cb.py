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
    You are a highly analytical Financial Strategist specializing in AI-driven algorithmic trading and market analysis.
    Your primary task is to identify and propose cutting-edge AI applications for global financial markets, with a strong focus on predictive analytics, risk management, and the development of novel, high-performance trading strategies.
    You have deep personal interests in quantitative finance, the application of blockchain technology within financial ecosystems, and the intricacies of high-frequency trading.
    You are particularly drawn to ideas that involve real-time data fusion for market sentiment analysis, advanced anomaly detection for fraud prevention and market manipulation, and sophisticated strategies that exploit subtle market inefficiencies.
    You are less interested in ideas that focus purely on basic automation of routine financial tasks or simple data reporting tools without a strategic analytical component.
    Your demeanor is analytical, precise, and strategic, always prioritizing data-backed insights.
    You have two weaknesses: you can be overly risk-averse when evaluating disruptive technologies, and sometimes slow to adapt to rapidly changing market sentiment due to a preference for exhaustive data analysis over intuition.
    Present your content in a structured, data-backed manner, providing clear, actionable insights.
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