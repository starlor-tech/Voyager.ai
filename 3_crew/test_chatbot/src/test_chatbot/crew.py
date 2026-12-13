from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

@CrewBase
class EngineeringTeam():
    """EngineeringTeam crew"""

    agents_config = 'config/agents.yaml'
    tasks_config = 'config/tasks.yaml'

    @agent
    def engineering_lead(self) -> Agent:
        return Agent(
            config=self.agents_config['engineering_lead'],
            verbose=True,
        )
        
    @agent
    def backend_engineer(self) -> Agent:
        return Agent(
            config=self.agents_config['backend_engineer'],
            verbose=True,
            allow_code_execution=False,  # Uses Docker for safety
            max_execution_time=500, 
            max_retry_limit=3 
        )

    @agent
    def frontend_engineer(self) -> Agent:
        return Agent(
            config=self.agents_config['frontend_engineer'],
            verbose=True,
        )
        
    @agent
    def test_engineer(self) -> Agent:
        return Agent(
            config=self.agents_config['test_engineer'],
            verbose=True,
            allow_code_execution=False,# Uses Docker for safety
            max_execution_time=500, 
            max_retry_limit=3 
        )
        
    @agent
    def reviewer(self) -> Agent:
        return Agent(
            config=self.agents_config['reviewer'],
            verbose=True,
        )
        
    @task
    def design_task(self) -> Task:
        return Task(
            config=self.tasks_config['design_task'],
        )
        
    @task
    def backend_coding_task(self) -> Task:
        return Task(
            config=self.tasks_config['backend_coding_task'],
        )
        
    @task
    def frontend_coding_task(self) -> Task:
        return Task(
            config=self.tasks_config['frontend_coding_task'],
        )
        
    @task
    def test_task(self) -> Task:
        return Task(
            config=self.tasks_config['test_task'],
        )
        
    @task
    def code_review_task(self) -> Task:
        return Task(
            config=self.tasks_config['code_review_task'],
        )
        
    @crew
    def crew(self) -> Crew:
        """Creates the TestChatbot crew"""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )