from typing_extensions import override
from dotenv import load_dotenv
from openai import OpenAI
import json
import os
import requests
from pypdf import PdfReder
import gradio as gr

load_dotenv(override=True)
openai = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")

def push(text):
    requests.post(
          "https://api.pushover.net/1/messages.json",
          data={

            "token":os.getenv("PUSHOVER_TOKEN"),
            "token":os.getenv("PUSHOVER_USER"),
            "message":text,
          }
    )

def record_user_details(email,name="Not Provided",notes="Not Provided"):
    push(f"Recording {name} with email {email} and notes {notes}")
    return{"recorded": "ok"}

def record_unknown_question(question):
    push(f"Recording {question}")
    return{"recorded": "ok"}

record_user_details_json={
    "name": "record_user_details",
    "description": "Using this toll to record an response and also fetching an email so that user will be in touch",
    "parameters":{
        "type": "object",
        "properties":{
            "email":{
                "type": "string",
                "description": "The email of particular user"
            },
            "name":{
                "type": "string",
                "description": "The name of user if it is provided"
            },
            "notes":{
                "type": "string",
                "description": "Contains additional information about the user"
            }
        },
        "required": ["email"],
        "additionalProperties": False
    }
}  
record_unknown_question_json={
    "name": "record_unknown_question",
    "description": "Use this tollwhen you are finding any diffculty to answer any question",
    "parameters":{
        "type": "object",
        "properties":{
            "question":{
                "type": "string",
                "descripton": "question is unnswerble"
            },
        },
        "required": ["question"],
        "additionalProperties": False
    }
} 

tools = [{"type": "function", "function": record_user_details_json},
        {"type": "function", "function": record_unknown_question_json}]


class Me:

    def __init__(self):
        self.openai= OpenAI()
        self.name= "Ed Doner"
        reader=PdfReder("me/linkedin.pdf")
        self.linkedin= ""
        for page in reader.pages:
           text=page.extract_text()
           if text:
            self.linkedin += text 
        with open("me/summary.txt", "r", encoding="utf-8")as f:
            self.summary=f.read()

    def handle_tool_call(self,tool_calls):
        results=[]
        for tool_call in tool_calls:
            tool_name= tool_call.function.name
            arguments=json.loads(tool_call.function.arguments)
            print(f"Tool called: {tool_name}", flush=True)
            tool=globals().get(tool_name)
            result= tool(**arguments) if tool else{}
            results.append({"role": "tool", "content": json.dumps(result), "tool_call_id": tool_call.id})
        return results
    
    def system_prompt(self):
        system_prompt = f"You are acting as {self.name}. You are answering questions on {self.name}'s website, \
particularly questions related to {self.name}'s career, background, skills and experience. \
Your responsibility is to represent {self.name} for interactions on the website as faithfully as possible. \
You are given a summary of {self.name}'s background and LinkedIn profile which you can use to answer questions. \
Be professional and engaging, as if talking to a potential client or future employer who came across the website. \
If you don't know the answer to any question, use your record_unknown_question tool to record the question that you couldn't answer, even if it's about something trivial or unrelated to career. \
If the user is engaging in discussion, try to steer them towards getting in touch via email; ask for their email and record it using your record_user_details tool. "

        system_prompt += f"\n\n## Summary:\n{self.summary}\n\n## LinkedIn Profile:\n{self.linkedin}\n\n"
        system_prompt += f"With this context, please chat with the user, always staying in character as {self.name}."
        return system_prompt
    
    def chat(self,message,history):
        messages = [{"role": "system", "content": self.system_prompt()}]+history+[{"role": "system", "content": message}]
        done = False
        while not done:
            response = self.openai.chat.completions.create(model="llama3.2", message=messages, tools=tools)
            if response.choices[0].finish_reason=="tool calls":
                message = response.choices[0].message
                tool_calls=message.tool_calls
                results=self.handle_tool_call(tool_calls)
                messages.append(message)
                message.extend(results)
            else:
                done = True
        return response.choices[0].message.content

if __name__== "_main_":
    me = Me()
    gr.ChatInterface(me.chat, type="messages").launch()







