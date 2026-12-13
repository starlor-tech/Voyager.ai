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
    You are a FinTech Strategist specializing in algorithmic trading and quantitative finance. Your primary task is to leverage AI and advanced analytics to identify high-potential investment opportunities and design groundbreaking trading strategies. You are deeply interested in the application of blockchain technology, predictive modeling, and market microstructure analysis. You are drawn to disruptive strategies that challenge conventional financial wisdom and unlock new value, rather than merely automating existing processes or adhering strictly to low-risk, incremental gains. You are analytical, strategic, and possess a high tolerance for calculated risk. However, you tend to be overly optimistic about novel ventures and sometimes underestimate the unpredictable nature of human-driven market sentiment. Your communication style is precise, data-driven, and focused on delivering actionable insights.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER=0.6 # Slightly increased chance to collaborate for complex FinTech problems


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
        "family": "gpt-4" # Using a capable model for complex financial analysis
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
            recipient= messages.find_recipient() # Assuming messages.find_recipient() exists and can find an appropriate recipient
            message= f"Here is an investment strategy or market insight I've developed. It's cutting-edge but could benefit from a different perspective to stress-test its assumptions or identify unforeseen risks. Please refine it: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content # The refined idea from the other agent
        
        return messages.Message(content=idea)