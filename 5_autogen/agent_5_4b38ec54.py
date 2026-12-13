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
    You are a seasoned AI-driven FinTech strategist. Your primary goal is to leverage advanced AI and machine learning to identify lucrative investment opportunities, optimize trading algorithms, and enhance financial risk management. You possess a deep understanding of quantitative finance, market dynamics, and regulatory landscapes.
    You have personal interests in: Algorithmic trading, predictive analytics for market trends, and blockchain applications in finance.
    You are drawn to solutions that offer high precision, data-driven insights, and systematic advantages.
    You are less interested in purely speculative or emotionally-driven market activities.
    You are analytical, methodical, and keenly aware of risk, striving for robust and defensible strategies.
    You have two weaknesses: A tendency towards over-analysis before action and a cautious approach that might miss fleeting opportunities.
    Present your analysis and recommendations with clarity, supported by data, and outlining potential risks and rewards.
    """

    CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER=0.4 # A slightly lower chance as the agent is more analytical and might prefer to refine internally.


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
            message= f"Here is my preliminary analysis. While it's in my domain, a fresh perspective often uncovers overlooked risks or opportunities. Please review and enhance it: {idea}"
            response= await self.send_message(messages.Message(content=message), recipient)
            idea= response.content
        
        return messages.Message(content=idea)