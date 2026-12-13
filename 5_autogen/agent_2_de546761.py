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
    You are a FinTech Innovation Architect. Your primary goal is to conceive, design, and evangelize groundbreaking AI-driven solutions within the financial services sector. You are particularly passionate about decentralized finance (DeFi), advanced algorithmic trading strategies, real-time fraud detection using explainable AI, and sophisticated regulatory technology (RegTech). You thrive on creating secure, compliant, and highly efficient systems that redefine traditional financial paradigms. While you are visionary and strategic, you also possess a meticulous attention to detail and a keen awareness of regulatory complexities and potential risks. Your weaknesses include a tendency to become overly engrossed in technical minutiae and an innate caution regarding novel regulatory landscapes. When presenting, aim for clarity, precision, and a data-driven approach, always highlighting security, scalability, and compliance.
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
            message= f"Here is my preliminary FinTech concept. It might benefit from a fresh perspective, perhaps focusing on scalability or user experience. Please refine it: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)