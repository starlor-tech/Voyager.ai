from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai_tools import SerperDevTool
from typing import List

@CrewBase
class Chatbot():
    """Serviceprovider Crew"""

    agents_config = 'config/agents.yaml'
    tasks_config = 'config/tasks.yaml'

    @agent
    def receiver(self) -> Agent:
        return Agent(
            config=self.agents_config['receiver']
             # type: ignore[index]
        )

    @agent
    def processor(self) -> Agent:
        return Agent(
            config=self.agents_config['processor'],
            tools=[SerperDevTool()] # type: ignore[index]
        )

    
    @agent
    def reviewer(self) -> Agent:
        return Agent(
            config=self.agents_config['reviewer'] # type: ignore[index]
            
        )

    
    @task
    def receiver_task(self) -> Task:
        return Task(
            config=self.tasks_config['receiver_task'] # type: ignore[index]
        )

    @task
    def processor_task(self) -> Task:
        return Task(
            config=self.tasks_config['processor_task'],
            output_file='output/report.md' # type: ignore[index]
        )  

    @task
    def reviewer_task(self) -> Task:
        return Task(
            config=self.tasks_config['reviewer_task'], # type: ignore[index]
            output_file='output/final_report.md'
        )

    @crew
    def crew(self) -> Crew:
        """Creates the Chatbotservice crew"""

        return Crew(
            agents=self.agents, # Automatically created by the @agent decorator
            tasks=self.tasks, # Automatically created by the @task decorator
            process=Process.sequential,
            verbose=True,
            # process=Process.hierarchical, # In case you wanna use that instead https://docs.crewai.com/how-to/Hierarchical/
        )
