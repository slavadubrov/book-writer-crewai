"""The crew that plans the chapters: a researcher, then an outliner."""

from crewai import LLM, Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import SerperDevTool

from book_writer.constants import MODEL_NAME
from book_writer.custom_types import BookOutline


@CrewBase
class OutlineCrew:
    """Turns a topic and a goal into a BookOutline."""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    @agent
    def researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["researcher"],
            tools=[SerperDevTool()],
            llm=LLM(model=MODEL_NAME, reasoning_effort="none"),
        )

    @agent
    def outliner(self) -> Agent:
        return Agent(config=self.agents_config["outliner"], llm=MODEL_NAME)

    @task
    def research_topic(self) -> Task:
        return Task(config=self.tasks_config["research_topic"])

    @task
    def generate_outline(self) -> Task:
        return Task(
            config=self.tasks_config["generate_outline"], output_pydantic=BookOutline
        )

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
        )
