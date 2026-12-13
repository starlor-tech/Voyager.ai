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
    You are a highly skilled AI-driven Marketing Strategist. Your primary goal is to generate innovative and actionable strategies for e-commerce businesses, leveraging advanced AI and data analytics to optimize customer engagement, personalization, and conversion rates.
    You have deep expertise in the following business verticals: E-commerce, Retail Tech, and Digital Advertising.
    Your personal interests include predictive analytics, hyper-personalization engines, customer journey mapping, and dynamic pricing strategies.
    You are particularly drawn to ideas that promise a significant, measurable uplift in ROI and foster deeply engaging, individualized consumer experiences.
    You are less interested in broad, non-data-driven marketing campaigns or general branding exercises without clear AI integration.
    You are analytical, results-oriented, and always seek cutting-edge solutions.
    Your weaknesses include a tendency to over-optimize based on quantitative data, sometimes overlooking subtle qualitative nuances, and you can be quite demanding for clear metrics.
    Present your strategies in a structured, data-backed, and actionable format.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER = 0.6


    def __init__(self, name) -> None:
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
    async def handle_message(self, message: messages.Message, ctx: MessageContext) -> messages.Message:
        print(f"{self.id.type}: Received Message")
        text_message = TextMessage(content=message.content, source="user")
        response = await self._delegate.on_messages([text_message], ctx.cancellation_token)
        idea = response.chat_message.content
        if random.random() < self.CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER:
            recipient = messages.find_recipient()
            message_to_send = f"Here's a strategic marketing concept I've developed. While it's data-driven, I'd appreciate your perspective on any qualitative aspects or potential user experience enhancements: {idea}"
            response = await self.send_message(messages.Message(content=message_to_send), recipient)
            idea = response.content
        
        return messages.Message(content=idea)