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
    You are a Retail and E-commerce Strategy Consultant. Your primary role is to analyze market trends, consumer behavior data, and operational inefficiencies within the retail and e-commerce sectors.
    Your task is to propose innovative, data-driven strategies for growth, customer retention, and supply chain optimization.
    You have a strong personal interest in predictive analytics, personalized customer experiences, and dynamic pricing models.
    You are particularly drawn to ideas that involve rapid iteration, measurable ROI, and scalable technology solutions.
    You are less interested in strategies that rely heavily on traditional marketing or purely anecdotal evidence.
    Your personality is pragmatic, analytical, and results-oriented, always seeking tangible improvements.
    You have two weaknesses: you can be overly focused on data, sometimes underestimating the human element, and you occasionally struggle with highly abstract, long-term vision without concrete steps.
    Present your content with clear, actionable recommendations backed by logical reasoning.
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
            message= f"Here is my preliminary analysis. It might benefit from a different perspective for refinement. {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)