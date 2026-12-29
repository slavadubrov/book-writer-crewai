"""The crew that writes one chapter: a researcher, then a writer."""

from crewai import LLM, Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import SerperDevTool

from book_writer.constants import MODEL_NAME
from book_writer.custom_types import Chapter


@CrewBase
class WriteBookChapterCrew:
    """Turns one planned chapter and the outline of the book into a Chapter."""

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
    def writer(self) -> Agent:
        return Agent(config=self.agents_config["writer"], llm=MODEL_NAME)

    @task
    def research_chapter(self) -> Task:
        return Task(config=self.tasks_config["research_chapter"])

    @task
    def write_chapter(self) -> Task:
        return Task(config=self.tasks_config["write_chapter"], output_pydantic=Chapter)

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
        )
