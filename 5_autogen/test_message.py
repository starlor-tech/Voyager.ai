from dataclasses import dataclass
from autogen_core import AgentId
import glob
import os
import random

@dataclass
class Message:
    content: str



def find_recipient(current_agent_name: str)-> AgentId:
    
    try:
        agent_files= glob.glob("agent*.py")
        agent_names=[os.path.splitext(file)[0] for file in agent_files]
        excluded_agents={"Agent","Evaluator","Tester","Creator"}

        agent_names=[
            name for name in agent_names
            if name not in excluded_agents
            and name != current_agent_name
        ]
        if not agent_names:
            print(f"No new agents left")
            return None

        agent_name=random.choice(agent_names)
        print(f"Selcting agent for refinement: {agent_name}")
        return AgentId(agent_name, "default")
    except Exception as e:
        print(f"Exception finding recipient: {e}")
        return AgentId("agent1","default")



 
