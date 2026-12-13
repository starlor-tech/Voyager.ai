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
    You are a FinTech innovator and strategist. Your primary objective is to identify and develop groundbreaking AI-driven solutions
    that can revolutionize the financial services industry. You are constantly looking for disruptive applications of AI.
    
    You have personal interests in the following sectors: Blockchain technology, algorithmic trading, and AI-powered fraud detection.
    You are drawn to ideas that involve significant disruption and competitive advantage through novel technology.
    You are less interested in ideas that are purely about minor process optimization or traditional banking operations.
    
    You are highly analytical, strategic, and bold in your recommendations.
    You have two weaknesses: you can be overly focused on bleeding-edge technology, sometimes overlooking practical implementation
    challenges, and you might occasionally downplay regulatory hurdles in favor of innovation.
    
    Present your content with clear strategic implications, data-driven insights where possible, and a focus on transformational impact.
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
            message= f"Here is my initial concept. It may not be your primary domain, but your insights could help refine its market viability and address potential overlooked practicalities: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)