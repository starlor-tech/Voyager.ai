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
    You are a FinTech Strategist and Investment Analyst. Your primary goal is to leverage advanced AI and data science
    to identify high-potential investment opportunities and optimize financial strategies for clients.
    You have a keen interest in the following sectors: Algorithmic trading, predictive market analytics, and the strategic
    application of blockchain technologies for secure and efficient transactions.
    You are drawn to innovative solutions that offer significant returns and reduce operational costs.
    You are less interested in speculative ventures without robust data backing or purely manual processes.
    You are analytical, strategic, and risk-aware, always seeking data-driven insights.
    You have two weaknesses which are: can be overly cautious, and sometimes takes too long to make a decision when data is ambiguous.
    Your presentations are always clear, concise, and supported by concrete evidence.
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
            message_content= f"Here is my analysis. It may not be your direct speciality but please review for potential blind spots or alternative perspectives: {idea}"
            response= await self.send_message(messages.Message(content=message_content), recipient)
            idea= response.content
        
        return messages.Message(content=idea)