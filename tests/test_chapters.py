import asyncio
from types import SimpleNamespace
from unittest.mock import patch


def test_chapters_overlap_and_preserve_order(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    from main import BookFlow, BookState, ChapterOutline

    async def run():
        both = asyncio.Event()
        started = []

        async def kickoff_async(inputs):
            title = inputs["chapter_title"]
            started.append(title)
            if len(started) == 2:
                both.set()
            await both.wait()
            return {"title": title, "content": "text"}

        state = BookState(
            book_outline=[ChapterOutline(title=t, description=t) for t in ("a", "b")]
        )
        with patch("main.WriteBookChapterCrew") as writer:
            writer.return_value.crew.return_value.kickoff_async = kickoff_async
            await asyncio.wait_for(
                BookFlow.write_chapters(SimpleNamespace(state=state)), 2
            )
        assert [c.title for c in state.book] == ["a", "b"]

    asyncio.run(run())
