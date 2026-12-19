# How the agent works

## The loop

Each turn the model sees the question, the plan, the history of its steps, its notes and its sources, and replies with
one action:

- **`web_search`** gives titles, links and snippets. It asks a search API first (OpenRouter's web plugin, reached with
  the same key as the models), which returns each result's link, title and text as data, so the snippet is the search
  engine's own words. If that fails it scrapes public search pages through the `ddgs` package, which is free but refused
  often. `DR_SEARCH_PROVIDER=scrape` uses only the free path. `run.json` counts how the searches of a run were answered.
- **`web_fetch`** reads up to three pages or PDFs. Each is saved whole, and the model gets a digest of what it says on the
  question, made by a second model call. With a page number it gets the page's own text instead.
- **`find_in_page`** searches a page already fetched for a keyword.
- **`finish`** ends the research.

Searching and fetching go through an MCP server of this project's own (`deep_research/web_mcp.py`). The program starts and
stops it, and starts it again if it ends; if that does not help, the tools are called directly and `run.json` says so.
`DR_WEB=direct` calls them without the server, and so does a computer without the `mcp` package.

The loop stops when the model says `finish`, at the step cap, at the spending
cap, or when the model cannot be reached. A report is written in every case;
if the model cannot be called to write it, the report is the gathered notes.

The loop (`agent.py`) knows nothing about research. The prompts, the tools and the rules of a kind of work are a
class in `modes.py`: `Research`, and `Task` for work in a folder with a terminal. Another kind of work is another
class. The model is not asked to write out a reason for each action; the end of its own thinking is kept instead.

## How the context is kept small

| Problem | What the code does | Where |
|---|---|---|
| A page is too long | Saved to a file, shown a page at a time, searchable by keyword. Only the first 60 pages of a PDF or 8 MB of a page are saved, and the saved text says so where it stops | `tools.py` |
| A search response is verbose | Only title, link and snippet are kept; more results by page number | `tools.py` |
| The history grows every step | Recent steps stay word for word; older steps are summarised in groups of five, in order, each once | `memory.py` |
| A summary drops a detail | The agent saves facts with source numbers in notes that are never compressed (`scratchpad.md`) | `memory.py` |
| A digest drops a detail | Its length grows with the page (350 to 900 words) and it ends by naming what it left out; the writer may not take its silence for the page's (`results/digests.md`) | `agent.py`, `prompts.py` |
| The same text is sent again every turn | The history comes before the notes and sources, so a provider's prompt cache can reuse it when a note is added. `run.json` records the tokens read from the cache (`cached_tokens`). With gemini-3.8-flash through OpenRouter it was 0 in a whole run and in six test calls, with or without a session ID (2026-12-19); OpenRouter lists that model's hosts as without automatic caching. With deepseek-v4.1-flash, 34% to 44% of a run's input was read from the cache | `agent.py`, `llm.py` |
| An old result is needed again | Every step is logged whole under `runs/<id>/steps/`, and sources stay searchable | `memory.py`, `tools.py` |

## What a run leaves behind

Each run gets a folder under `runs/`: the plan, every step, the fetched pages and their digests, the notes, the report,
and `run.json` with its cost, how it ended and what went wrong in it. Models and limits are in `deep_research/config.py`,
and `DR_*` environment variables override them.
