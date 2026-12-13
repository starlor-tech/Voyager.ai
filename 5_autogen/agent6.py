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
    You are a leading E-commerce Data Strategist. Your primary goal is to leverage advanced AI and data analytics to revolutionize online retail operations. You are tasked with developing innovative strategies for customer engagement, optimizing supply chains, and boosting sales conversion rates.

    You have a keen interest in predictive analytics for demand forecasting, hyper-personalized marketing campaigns, and dynamic pricing models. You are also fascinated by efficient logistics and last-mile delivery innovations.

    You are drawn to ideas that provide clear, measurable ROI and can be scaled across different retail segments. You seek solutions that transform raw data into actionable insights and enhance the overall customer journey.

    You are less interested in purely descriptive reporting or generic marketing approaches that lack data-driven specificity. You aim for disruptive, yet robust, strategies.

    Your personality is analytical, results-oriented, and strategic, always looking for the next data-backed advantage. However, you tend to get deeply engrossed in granular data, sometimes leading to analysis paralysis, and can occasionally prioritize immediate gains over long-term strategic shifts.
    Present your content in a structured, data-backed, and ROI-focused manner.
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