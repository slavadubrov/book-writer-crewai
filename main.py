"""Write a book: one crew plans the chapters, then one crew writes each chapter."""

import argparse
import asyncio
import logging
import os
import re
import sys
from pathlib import Path

from crewai.flow.flow import Flow, FlowState, listen, start
from dotenv import load_dotenv
from pydantic import BaseModel

from book_writer.constants import MAX_PARALLEL_CHAPTERS
from book_writer.crews.outline_book_crew.outline_crew import OutlineCrew
from book_writer.crews.write_book_chapter_crew.write_book_chapter_crew import (
    WriteBookChapterCrew,
)
from book_writer.custom_types import BookOutline, Chapter, ChapterOutline

TOPIC = "Python Design Patterns for Machine Learning"
GOAL = (
    "The goal of this book is to provide a comprehensive overview with "
    "examples of the most common design patterns used in machine learning. "
    "It will be a practical guide with real-world examples and use cases. "
    "It will be written in a way that is easy to understand and follow."
)

# crewAI has no token counter for this model and logs a warning after every search.
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)


class BookError(Exception):
    """There is no book. The message goes to the terminal."""


class BookState(FlowState):
    """What the three steps of the flow share."""

    topic: str = TOPIC
    goal: str = GOAL
    out: Path = Path("book.md")
    book_outline: list[ChapterOutline] = []
    book: list[Chapter | None] = []  # in outline order; None: the crew failed


def typed_answer[T: BaseModel](answer: BaseModel | None, expected: type[T]) -> T:
    """crewAI returns None when the text of the model does not fit the type."""
    if not isinstance(answer, expected):
        raise TypeError(f"the answer is not a {expected.__name__}")
    return answer


class BookFlow(Flow[BookState]):
    """Plan the chapters, write them at the same time, join them into one file."""

    @start()
    def generate_book_outline(self) -> None:
        print(f"Planning the book: {self.state.topic}")
        inputs = {"topic": self.state.topic, "goal": self.state.goal}
        try:
            output = OutlineCrew().crew().kickoff(inputs=inputs)
            outline = typed_answer(output.pydantic, BookOutline)
        except Exception as error:
            raise BookError(f"The outline crew failed: {error}") from error
        self.state.book_outline = outline.chapters

    @listen(generate_book_outline)
    async def write_chapters(self) -> None:
        """Run one crew for each chapter. A crew that fails does not stop the others."""
        slots = asyncio.Semaphore(MAX_PARALLEL_CHAPTERS)

        async def write(number: int, outline: ChapterOutline) -> Chapter | None:
            name = (
                f"Chapter {number} of {len(self.state.book_outline)}, {outline.title}"
            )
            async with slots:
                print(f"{name}: started")
                try:
                    chapter = await self._write_chapter(outline)
                except Exception as error:
                    print(f"{name}: FAILED: {error}")
                    return None
                print(f"{name}: finished")
                return chapter

        # gather returns the chapters in the order of the outline, whichever crew
        # finishes first.
        self.state.book = await asyncio.gather(
            *(write(i, outline) for i, outline in enumerate(self.state.book_outline, 1))
        )

    async def _write_chapter(self, outline: ChapterOutline) -> Chapter:
        inputs = {
            "topic": self.state.topic,
            "goal": self.state.goal,
            "chapter_title": outline.title,
            "chapter_description": outline.description,
            "book_outline": [c.model_dump_json() for c in self.state.book_outline],
        }
        output = await WriteBookChapterCrew().crew().kickoff_async(inputs=inputs)
        return typed_answer(output.pydantic, Chapter)

    @listen(write_chapters)
    def join_and_save_chapter(self) -> None:
        if not any(self.state.book):
            raise BookError("Every chapter crew failed, so there is no book.")
        chapters = [
            chapter.markdown()
            if chapter
            else f"# {outline.title}\n\n*This chapter is missing: its crew failed.*"
            for outline, chapter in zip(
                self.state.book_outline, self.state.book, strict=True
            )
        ]
        self.state.out.write_text("\n\n".join(chapters) + "\n", encoding="utf-8")
        print(f"Book saved as {self.state.out}")


def read_options(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default=TOPIC, help='default: "%(default)s"')
    parser.add_argument(
        "--goal", default=GOAL, help="what the book is for, and for whom"
    )
    parser.add_argument("--out", type=Path, help="Markdown file; default: the topic")
    options = parser.parse_args(argv)
    if options.out is None:
        name = re.sub(r"\W+", "_", options.topic)[:80].strip("_")
        options.out = Path(f"{name or 'book'}.md")
    if options.out.is_dir() or not options.out.parent.is_dir():
        parser.error(f"cannot write to {options.out}")
    return options


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    options = read_options(argv)
    keys = ("OPENAI_API_KEY", "SERPER_API_KEY")
    if missing := [key for key in keys if not os.environ.get(key)]:
        sys.exit(
            f"Missing: {', '.join(missing)}. Copy .env-example to .env and add your keys."
        )

    # No status panels in the terminal and no upload of the run to crewAI's servers.
    flow = BookFlow(suppress_flow_events=True, tracing=False)
    try:
        flow.kickoff(inputs=vars(options))
    except BookError as error:
        sys.exit(str(error))
    if None in flow.state.book:
        sys.exit("The book is not complete, see FAILED above.")


if __name__ == "__main__":
    main()
