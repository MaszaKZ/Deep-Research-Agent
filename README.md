# Deep research agent, built from scratch

A research agent written without an agent framework, and the tools to measure
how good its reports are. Coursework for lecture 4.4 (LLM agents).

## What it does

1. **Plans.** The model writes a research plan; you confirm or change it.
2. **Researches in a loop.** Each turn the model sees the question, the plan,
   its notes, its sources and its step history, and replies with one action:
   - `web_search`: titles, links and snippets (DuckDuckGo through the `ddgs`
     package, falling back to Bing, Yahoo and Google when DuckDuckGo does not answer)
   - `web_fetch`: read a page or PDF, one page of text at a time
   - `find_in_page`: keyword search inside a source already fetched
   - `finish`
3. **Writes** a cited report from the notes and sources.

The loop stops when the model says `finish`, at the step cap, at the spending
cap, or when the model cannot be reached. A report is written in every case;
if the model cannot be called to write it, the report is the gathered notes.

## How the context is kept small

| Problem | What the code does | Where |
|---|---|---|
| A page is too long | Saved whole to a file, shown a page at a time, searchable by keyword | `tools.py` |
| A search response is verbose | Only title, link and snippet are kept; more results by page number | `tools.py` |
| The history grows every step | Recent steps stay word for word; older steps are summarised in groups of five, in order, each once | `memory.py` |
| A summary drops a detail | The agent saves facts with source numbers in notes that are never compressed (`scratchpad.md`) | `memory.py` |
| An old result is needed again | Every step is logged whole under `runs/<id>/steps/`, and sources stay searchable | `memory.py`, `tools.py` |

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Set `OPENROUTER_API_KEY`. Models and limits are in `deep_research/config.py`
and can be overridden with `DR_*` environment variables.

## Use

```powershell
.venv\Scripts\python -m deep_research ask "your question"
```

Each run gets a folder under `runs/` with the plan, every step, the fetched
pages, the notes, the report and what it cost.

## Evaluation

```powershell
.venv\Scripts\python -m deep_research run --limit 5     # agent reports for queries.jsonl
.venv\Scripts\python -m deep_research judge --limit 5   # scores, written to results/
.venv\Scripts\python -m deep_research agreement         # judge against your own scores
.venv\Scripts\python -m deep_research queries --n 45    # grow the question set
.venv\Scripts\python -m deep_research judge-check     # does the judge notice a damaged report?
```

- **Counted by program (free):** words, citations, sources read and cited,
  citations to sources never read, paragraphs with no citation.
- **Statement support:** a sample of cited statements, table rows included, is
  checked against the saved text of the source each one cites. A statement that
  cites only sources the run never read counts as unsupported. This is the
  hallucination measure.
- **Rubric:** a judging model (a different model from the agent) reads the report, but is
  never asked for a score. It answers specific questions: is each part of the question
  answered, does the report open with a direct answer, is each heading followed by its own
  content, and so on. The program turns the answers into 1 to 5 scores for coverage,
  accuracy, citations, clarity and structure. Asked for scores directly, the model gave
  nearly everything top marks.
- **Against other systems:** save a report from Gemini or ChatGPT deep research
  for the same question as `references/<id>/<name>.md`. It gets the same rubric
  scores, and the judge counts how many of its key points the agent also makes.
- **Checking the judge:** put your own scores in `human_scores.csv`
  (`id,system,coverage,accuracy,citations,clarity,structure`; system is `agent`
  or the reference file's name). `agreement` shows how often the judge matches.

- **Checking the judge against damage:** `judge-check` damages a report by program in four
  ways (citations removed, second half removed, order scrambled, numbers changed) and shows
  whether the score each should lower does fall. The result is in `results/judge_check.md`.

## Task mode: a terminal, with permission control

With a terminal the same loop becomes an agent that works in a folder on the computer:

```
python -m deep_research task "what to do" --dir FOLDER [--allow python]
```

It gains two tools, `run_command` and `write_file`, beside the web tools. Every command the
model proposes is judged before it runs (`deep_research/permissions.py`):

| Decision | What falls under it | What happens |
|---|---|---|
| allow | commands that only read, on paths inside the working folder (`dir`, `type`, `findstr`, `git status` ...) | runs at once |
| ask | everything else, which includes running a program, installing a package and deleting a file | you see the command and the reason, and answer yes, no, or always for that program |
| refuse | changing anything outside the folder, administrator rights, the network from the shell, another shell inside the command, reading secrets, sweeping deletes | never runs; the agent is told no and told not to try another route |

`--allow python` approves a program in advance; it is still held to the refuse rules. With
nobody at the keyboard, a command that needs approval is not run.

Commands run in the working folder with an environment that has had every variable whose name
suggests a secret taken out (the API key among them). Output is saved whole to
`.agent/out-NNN.txt` in the folder, and the model is shown its start and end. A command is
stopped after 60 seconds.

This is a filter on the text of a command, not a sandbox. A program you approve can do whatever
your account can do. What the filter gives is that nothing runs unseen and the common ways of
doing damage are stopped before you are asked.

`examples/store_sales/` holds a small task for trying it: `make_data.py` writes a sales table
with known answers (kept out of the working folder), and `task.txt` is the task.

## The same task in three frameworks, and MCP

`examples/frameworks/` runs one small question with LangGraph, CrewAI and the OpenAI Agents SDK,
each using this project's own search and fetch, so that only the framework differs. The Agents
SDK example has no tools of its own: it gets them from `deep_research/mcp_server.py`, which
serves `web_search`, `web_fetch` and `find_in_page` over the Model Context Protocol to any MCP
client.

```
python -m venv .venv-frameworks
.venv-frameworks/Scripts/python -m pip install langgraph langchain-openai openai-agents mcp -r requirements.txt
python -m venv .venv-crewai
.venv-crewai/Scripts/python -m pip install crewai -r requirements.txt

.venv-frameworks/Scripts/python examples/frameworks/mcp_check.py     # the MCP server, no model, free
.venv-frameworks/Scripts/python examples/frameworks/run_all.py       # all three, a cent or so
```

What each run did, and what the frameworks do and do not give you compared with the loop
written here by hand, is in `results/frameworks.md`.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

The tests use scripted model replies and fake web tools, so they cost nothing.
