"""The typed answers of the two crews."""

from pydantic import BaseModel, Field


class ChapterOutline(BaseModel):
    """One planned chapter."""

    title: str
    description: str


class BookOutline(BaseModel):
    """The answer of the outline crew."""

    chapters: list[ChapterOutline] = Field(min_length=1)


class Chapter(BaseModel):
    """The answer of a chapter crew."""

    title: str
    content: str

    def markdown(self) -> str:
        """The content; it gets the title as a heading if it starts without one."""
        text = self.content.strip()
        return text if text.startswith("# ") else f"# {self.title}\n\n{text}"
