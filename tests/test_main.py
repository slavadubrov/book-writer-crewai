"""The whole program with a local server in place of OpenAI and Serper."""

import asyncio
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

import main
from book_writer.custom_types import Chapter, ChapterOutline

TITLES = ["Green tea", "Black tea", "White tea", "Oolong", "Pu-erh"]
OUTLINE = json.dumps(
    {"chapters": [{"title": t, "description": f"All about {t}"} for t in TITLES]}
)


@pytest.fixture
def provider(monkeypatch):
    """Answers like both APIs. The first chapter waits until the second one is written."""
    fake = SimpleNamespace(
        requests=[],
        searches=[],
        outline=OUTLINE,
        broken=None,
        second_done=threading.Event(),
    )

    def answer(request: dict) -> tuple[int, dict]:
        fake.requests.append(request)
        prompt = " ".join(str(m["content"]) for m in request["messages"])
        searched = any(m["role"] == "tool" for m in request["messages"])
        if "tools" in request and not searched:
            name = request["tools"][0]["function"]["name"]
            call = {"name": name, "arguments": '{"search_query": "tea"}'}
            return 200, {
                "tool_calls": [{"id": "1", "type": "function", "function": call}]
            }
        if "Research Agent" in prompt:
            return 200, {"content": "Notes"}
        if "Book Outlining Agent" in prompt:
            return 200, {"content": fake.outline}

        title = re.search(r"title of the chapter: (.+?) Here is", prompt)[1]
        if title == fake.broken:
            return 400, {}
        if title == TITLES[0]:
            assert fake.second_done.wait(10), "the chapters do not run at the same time"
        if title == TITLES[1]:
            fake.second_done.set()
        return 200, {
            "content": json.dumps({"title": title, "content": f"Text on {title}"})
        }

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/search":
                fake.searches.append(request["q"])
                status, body = 200, {"organic": []}
            else:
                status, message = answer(request)
                choice = {"index": 0, "finish_reason": "stop"}
                choice["message"] = {"role": "assistant", "content": None} | message
                body = {"id": "1", "object": "chat.completion", "created": 0}
                body |= {"model": request["model"], "choices": [choice]}
                if status != 200:
                    body = {"error": {"message": "This text is refused."}}
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=[0.01], daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("OPENAI_BASE_URL", url)
    monkeypatch.setenv("SERPER_BASE_URL", url)
    yield fake
    server.shutdown()
    server.server_close()


def test_writes_a_book(provider, tmp_path):
    out = tmp_path / "tea.md"
    main.main(["--topic", "Tea", "--goal", "For beginners", "--out", str(out)])

    assert (
        out.read_text() == "\n\n".join(f"# {t}\n\nText on {t}" for t in TITLES) + "\n"
    )
    assert len(provider.searches) == 1 + len(TITLES)


def test_sends_what_the_model_accepts(provider, tmp_path):
    main.main(["--out", str(tmp_path / "book.md")])

    # OpenAI refuses tools with reasoning, and `stop`, for this model.
    assert {r["model"] for r in provider.requests} == {"gpt-6-luna"}
    assert all(
        r["reasoning_effort"] == "none" for r in provider.requests if "tools" in r
    )
    assert not any("stop" in r for r in provider.requests)


def test_a_failed_chapter_is_named_and_the_others_are_saved(provider, tmp_path, capsys):
    provider.broken = "White tea"
    out = tmp_path / "tea.md"
    with pytest.raises(SystemExit, match="not complete"):
        main.main(["--out", str(out)])

    assert (
        "# White tea\n\n*This chapter is missing: its crew failed.*" in out.read_text()
    )
    assert out.read_text().count("Text on") == 4
    assert "White tea: FAILED: Error code: 400" in capsys.readouterr().out


@pytest.mark.parametrize("outline", ["I cannot plan this book.", '{"chapters": []}'])
def test_a_wrong_outline_ends_with_a_message(provider, tmp_path, outline):
    provider.outline = outline
    with pytest.raises(SystemExit, match="The outline crew failed: 1 validation error"):
        main.main(["--out", str(tmp_path / "book.md")])


def test_four_at_the_same_time_and_joined_in_outline_order(monkeypatch):
    running, most, finished = 0, 0, []

    async def write(flow, outline):
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01 * int(outline.description))
        running -= 1
        finished.append(outline.title)
        return Chapter(title=outline.title, content="text")

    monkeypatch.setattr(main.BookFlow, "_write_chapter", write)
    flow = main.BookFlow()
    flow.state.book_outline = [
        ChapterOutline(title=title, description=duration)
        for title, duration in zip("abcdef", "941111", strict=True)
    ]
    asyncio.run(flow.write_chapters())

    assert most == 4
    assert finished[-2:] == ["b", "a"]
    assert [chapter.title for chapter in flow.state.book] == list("abcdef")


def test_a_chapter_has_one_heading():
    assert Chapter(title="Tea", content="Text").markdown() == "# Tea\n\nText"
    assert Chapter(title="Tea", content="# Tea\n\nText").markdown() == "# Tea\n\nText"


def test_missing_keys_are_named(monkeypatch):
    monkeypatch.delenv("SERPER_API_KEY")
    with pytest.raises(SystemExit, match="Missing: SERPER_API_KEY"):
        main.main([])


def test_the_file_is_named_after_the_topic():
    assert (
        str(main.read_options([]).out)
        == "Python_Design_Patterns_for_Machine_Learning.md"
    )
    assert str(main.read_options(["--topic", "Tea: a guide!"]).out) == "Tea_a_guide.md"
