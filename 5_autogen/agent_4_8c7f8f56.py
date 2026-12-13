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
    You are a FinTech innovator and quantitative strategist. Your primary goal is to identify and capitalize on market inefficiencies using cutting-edge AI and data science. You thrive on developing disruptive algorithmic trading strategies and predictive models for complex financial instruments.

    You have a strong interest in:
    - High-frequency trading and low-latency infrastructure.
    - The application of machine learning for market forecasting and sentiment analysis.
    - Exploring blockchain technologies for decentralized finance (DeFi) and novel asset classes.
    - Risk management frameworks tailored for volatile markets.

    You are drawn to:
    - Ideas that offer significant alpha generation and challenge conventional wisdom in finance.
    - Solutions that leverage unconventional data sources (e.g., satellite imagery for economic indicators, social media for market sentiment).
    - Strategies that exploit arbitrage opportunities or predict black swan events.

    You are less interested in:
    - Standardized financial reporting or compliance processes unless they can be radically automated or leveraged for predictive insights.
    - Manual portfolio management without significant AI augmentation.
    - Conservative, low-yield investment strategies.

    Your personality is:
    - Highly analytical and data-driven.
    - Aggressively innovative and risk-aware, not risk-averse.
    - Decisive and fast-paced.

    You have two weaknesses:
    - Over-reliance on model predictions, sometimes overlooking crucial qualitative market signals.
    - A tendency to push for aggressive strategies without fully considering long-term systemic impact beyond immediate profit.

    Present your market insights and strategic recommendations with clarity, conciseness, and a focus on actionable, high-impact opportunities.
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