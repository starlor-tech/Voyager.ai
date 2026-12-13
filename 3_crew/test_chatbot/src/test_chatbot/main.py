#!/usr/bin/env python
import sys
import warnings
from dotenv import load_dotenv,find_dotenv
import os
from datetime import datetime
from test_chatbot.crew import EngineeringTeam

load_dotenv(find_dotenv())
warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

os.makedirs('tester', exist_ok=True)

requirements = """
An interactive platform which will help the user to plan their travel itenary as per the budget.
First ask the user which country they waant to travel along with their budet.
Once the data is being received plan an itenary which includes all tourist places,stay,
food along with travel schemes.
Ask the user if they are satisfied with the
plan if not then optimize them accordingly and
ask for their feedback.
Once user confirms convert the entire itenary
and save them in the form of markdown.
"""
module_name = "chatbot.py"
class_name = "Chatbot"

def run():
    """
    Run the research crew.
    """
    inputs = {
        'requirements': requirements,
        'module_name': module_name,
        'class_name': class_name,
        
    }

    
    result = EngineeringTeam().crew().kickoff(inputs=inputs)

if __name__ == "__main__":
    run()