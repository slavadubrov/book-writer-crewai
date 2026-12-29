# book-writer-crewai

This program turns a topic and a goal into a book in one Markdown file. A crew of two AI agents plans the chapters.
Then one crew for each chapter researches and writes it.

Use it to get a first draft of a long text, or to see how a [crewAI](https://github.com/crewAIInc/crewAI) `Flow` starts
one crew for each item of a list and joins the results in order. It is built from crewAI's example
[write_a_book_with_flows](https://github.com/crewAIInc/crewAI-examples/tree/main/flows/write_a_book_with_flows). This
version adds options for the topic, a limit of four crews at a time, and a book that is saved even if one chapter fails.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/chapters-at-once.dark.svg">
  <img alt="Timeline of a book with five chapters. The outline crew makes one outline. Four chapter crews start together, and the fifth starts when one of them is done. The code waits for all crews and joins the chapters in outline order. No crew sees the text of another chapter." src="docs/diagrams/chapters-at-once.svg" width="840">
</picture>

## Write a book

You need [uv](https://docs.astral.sh/uv/), an [OpenAI API key](https://platform.openai.com/api-keys) and a
[Serper](https://serper.dev) key for Google search. Serper gives a new account 2,500 free searches.

```sh
make setup
cp .env-example .env   # add your two keys
uv run main.py --topic "Testing Python services" \
  --goal "A practical guide for backend developers" --out testing.md
```

The terminal shows when each chapter starts and ends. Then the book is in `testing.md`. A file with that name is
replaced. Without options, the program writes a book on Python design patterns for machine learning.

The outliner decides how many chapters there are. If every researcher searches once, a book with 10 chapters needs
33 model calls and 11 searches. The text of these chapters is about 40,000 output tokens, or $0.02 with
[gpt-6-luna](https://developers.openai.com/api/docs/pricing). Research, reasoning and the outline come on top. This is
an estimate, not a measured run.

## Change it

| What | Where |
| --- | --- |
| Model, number of crews at the same time | `book_writer/constants.py` |
| Roles and tasks of the agents, length of a chapter | `agents.yaml` and `tasks.yaml` in `book_writer/crews/*/config/` |
| Order of the steps, format of the file | `main.py` |
| Print every step of the agents | `verbose=True` in the `Crew(...)` call of a crew |

## What to expect

- Two chapters can explain the same thing, because no crew sees the text of another chapter. Nothing checks the facts.
  Read the whole text before you use it.
- If a chapter fails, the others are still written. The book names the missing chapter, and the exit code is 1.
- crewAI sends anonymous usage data to its makers. `.env-example` shows how to turn this off.

## Development

`make help` lists all targets. `make check` runs Ruff, Pyrefly, Skylos and the tests. The tests run the whole program
against a local server that answers like OpenAI and Serper, so they need no key. Python 3.12 or newer; the default is 3.14.

License: [MIT](LICENSE) for my changes. The parts that come from crewAI's example, such as the prompts, belong to crewAI.
