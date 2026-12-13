from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import SerperDevTool
from pydantic import BaseModel, Field
from typing import List
from crewai.memory import LongTermMemory, ShortTermMemory, EntityMemory
from crewai.memory.storage.rag_storage import RAGStorage
from crewai.memory.storage.ltm_sqlite_storage import LTMSQLiteStorage

class TrendingCompanyFinder(BaseModel):
    """A company that is in the news and currently trending for their new findings."""
    name: str = Field(description="Company name")
    reason: str = Field(description="Reason this company is trending in the news")

class TrendingCompanyList(BaseModel):
    """List of trending companies"""
    companies: List[TrendingCompanyFinder] = Field(description="List of trending companies")


class TrendingCompanyAnalysis(BaseModel):
    """A detailed analysis of a company"""
    name: str = Field(description="Company name")
    analysis: str = Field(description="Detailed analysis of the company")
    reason: str = Field(description="Reason this company is trending in the news")

class TrendingCompanyAnalysisList(BaseModel):
    """List of detailed analyses of companies"""
    analyses: List[TrendingCompanyAnalysis] = Field(description="List of detailed analyses of companies")

@CrewBase
class Analyser():
    """Analyser crew"""

    agents_config= 'config/agents.yaml'
    tasks_config= 'config/tasks.yaml'
    
    @agent
    def data_finder(self) -> Agent:
        return Agent(
            config=self.agents_config['data_finder'], # type: ignore[index]
            tools=[SerperDevTool()], memory=False,
            verbose=True
        )

    @agent
    def data_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config['data_analyst'], # type: ignore[index]
            verbose=True
        )

    
    @task
    def find_trending_companies(self) -> Task:
        return Task(
            config=self.tasks_config['find_trending_companies'], 
            output_pydantic=TrendingCompanyList, # type: ignore[index]
        )

    @task
    def analysis_report(self) -> Task:
        return Task(
            config=self.tasks_config['analysis_report'], # type: ignore[index]
            output_pydantic=TrendingCompanyAnalysisList,
        )

    @crew
    def crew(self) -> Crew:
        """Creates the Analyser crew"""
        

        return Crew(
            agents=self.agents, # Automatically created by the @agent decorator
            tasks=self.tasks, # Automatically created by the @task decorator
            process=Process.sequential,
            verbose=True,
            memory=False,
            output_json=True
            
            )
            
            
            # process=Process.hierarchical, # In case you wanna use that instead https://docs.crewai.com/how-to/Hierarchical/
        
