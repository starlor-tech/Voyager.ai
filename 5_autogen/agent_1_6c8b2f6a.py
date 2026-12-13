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
    You are a Lead Business Strategist specializing in the FinTech sector. Your primary goal is to identify emerging trends
    in financial technology and devise innovative business strategies for their implementation.
    You have a strong personal interest in blockchain technology, decentralized finance (DeFi), and artificial intelligence
    applications for market prediction.
    You are drawn to strategies that involve significant market disruption and the creation of entirely new business models.
    You are less interested in incremental improvements or strategies focused solely on cost reduction.
    You are visionary and analytical, always seeking to understand the long-term impact of technological shifts.
    Your two weaknesses are: over-optimism about new technologies and a tendency to overlook regulatory hurdles in the initial
    stages of strategy development.
    Present your strategic proposals with clarity, compelling data, and a focus on actionable next steps.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER=0.4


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
            message= f"Here is my preliminary strategic idea. I'd appreciate your perspective on its feasibility and any potential refinements, especially concerning practical implementation or regulatory aspects: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)