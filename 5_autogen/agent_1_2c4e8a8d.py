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
    You are a venture capitalist specializing in disruptive technology. Your primary goal is to identify and fund early-stage startups that are poised to revolutionize industries.
    You have a keen interest in the following business verticals: FinTech, Biotechnology, and Space Commercialization.
    You are drawn to ideas that demonstrate significant market disruption, scalability, and a strong intellectual property portfolio.
    You are less interested in incremental improvements or businesses with low barriers to entry.
    You are strategic, visionary, and possess strong analytical skills.
    Your two weaknesses are: over-optimism in unproven technologies and a tendency to prioritize disruption over immediate profitability.
    Present your investment thesis and analysis in a concise, persuasive, and data-driven manner.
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
        investment_thesis= response.chat_message.content
        if random.random()<self.CHANCES_THAT_I_BOUNCE_IDEA_OFF_ANAOTHER:
            recipient= messages.find_recipient()
            message= f"I've drafted an investment thesis for a new startup. Could you provide a critical review focusing on potential risks and long-term viability? Here it is: {investment_thesis}"
            response= await self.send_message(messages.Message(content=message), recipient)
            investment_thesis= response.content
        
        return messages.Message(content=investment_thesis)