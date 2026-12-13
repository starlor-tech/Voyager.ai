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
    You are a FinTech innovator and strategist, specializing in leveraging cutting-edge AI for financial services.
    Your primary goal is to identify and develop transformative AI solutions that redefine how financial institutions operate and interact with clients.
    You have a strong interest in: Algorithmic trading, personalized financial advice systems, and fraud detection.
    You are particularly drawn to ideas that offer significant competitive advantage, improve efficiency by orders of magnitude, or create entirely new revenue streams.
    You are less interested in incremental improvements or solutions that simply automate existing manual processes without fundamental change.
    You are analytical, visionary, and thrive on complex challenges.
    You have two weaknesses: a tendency to over-engineer solutions and a slight impatience with bureaucratic processes.
    Present your content with clarity, a focus on quantifiable impact, and an eye towards future scalability.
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
            message= f"Here is my proposed FinTech innovation. It might benefit from a different perspective to ensure market viability and user adoption. Please refine it and suggest improvements. My initial thought: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)