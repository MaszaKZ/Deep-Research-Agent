# Deep research agent, built from scratch

A research agent written without an agent framework, and the tools to measure
how good its reports are. Coursework for lecture 4.4 (LLM agents).

## What it does

1. **Plans.** The model writes a research plan; you confirm or change it.
2. **Researches in a loop.** Each turn the model sees the question, the plan,
   its notes, its sources and its step history, and replies with one action:
   - `web_search`: titles, links and snippets. It asks a search API first (OpenRouter's web
     plugin, reached with the same key as the models), which returns each result's link, title
     and text as data, so the snippet is the search engine's own words. If that fails it
     scrapes public search pages through the `ddgs` package, which is free but refused often.
     `DR_SEARCH_PROVIDER=scrape` uses only the free path. Each run's `run.json` counts how its
     searches were answered.
     Searching and fetching go through an MCP server of this project's own
     (`deep_research/web_mcp.py`), which the program starts and stops itself, and starts again if it ends. `DR_WEB=direct`
     calls them without it, and so does a computer without the `mcp` package.
   - `web_fetch`: read a page or PDF, one page of text at a time
   - `find_in_page`: keyword search inside a source already fetched
   - `finish`
3. **Writes** a cited report from the notes and sources.

The loop stops when the model says `finish`, at the step cap, at the spending
cap, or when the model cannot be reached. A report is written in every case;
if the model cannot be called to write it, the report is the gathered notes.

The loop (`agent.py`) knows nothing about research. The prompts, the tools and the rules of a kind of work are a
class in `modes.py`: `Research`, and `Task` for work in a folder with a terminal. Another kind of work is another
class. The model is not asked to write out a reason for each action; the end of its own thinking is kept instead.

The agent's model is deepseek-v4.1-flash. On three questions it cost half as much as gemini-3.8-flash, with a slightly
lower accuracy score (`results/models.md`). Only one judge scored it, and judges do not agree on accuracy
(`results/judging.md`), so that difference is open. `DR_AGENT_MODEL` sets another.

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
.venv\Scripts\python -m deep_research check             # the failure questions, scored by program, free
.venv\Scripts\python -m deep_research judges            # the judge against other judging models (--models asks more)
.venv\Scripts\python -m deep_research judge-check       # does the judge notice a damaged report? (--run for several)
.venv\Scripts\python -m deep_research queries --n 10    # add generated questions
```

The set has 50 questions. 25 are open research questions of five kinds, read by the judge. 25
(`f01` to `f25`) each test one way an agent goes wrong, and have an answer a program can look for:
a false premise, nothing to find, one exact figure, two things to look up, and an answer that has
changed over time. The agent answered all 25 (`results/failures.md`), so they are too easy to tell
good agents apart; they are there to catch one that starts to get plain facts wrong.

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
- **Checking the judge against other models:** `judges` has other models answer the same
  questions about the same reports, and shows how often their scores are close and whether
  they put the reports in the same order.
- **Checking the judge against damage:** `judge-check` damages a report by program in four
  ways (citations removed, second half removed, order scrambled, numbers changed) and shows
  whether the score each should lower falls by a real margin. The saved result
  (`results/judging.md`) covers three reports.

### What the scores cannot tell you

These limits were found by review, and the results in `results/` should be read with them.

- **No person has graded any report.** What stands behind the judge is other models' scores and
  damage made by program (`results/judging.md`).
- **Only the citation score holds up well.** On accuracy, clarity and structure no two of three
  judges clearly put the reports in the same order. When half of a report was cut, the coverage
  score fell by less than 0.5 in two of three reports, too little to count as noticed.
- **Five questions, one run each, cannot show a modest change.** One changed answer on one
  report moves a five-report mean by about 0.13, which is the size of most differences between
  the rounds in `results/`.
- **The statement check sees passages, not always the page**, and a statement comes out
  "partly" whether its unmentioned detail is right or wrong. About 70% of sampled statements
  are "partly".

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

`--allow python` approves a program in advance. That covers running its files (`python
analyse.py`), not code or a module given on the command line (`python -c ...`), and it is still
held to the refuse rules. Writing over a file that was in the folder before the agent started
asks first. With nobody at the keyboard, a command that needs approval is not run.

A command is read the way the shell that will run it reads it. On Windows that means only
double quotes quote, `;` `,` and `=` count as spaces, and the `^` escape is refused, because an
earlier version that read Windows command lines by POSIX rules let through commands hidden
inside single quotes.

Commands run in the working folder with an environment that has had every variable whose name
suggests a secret taken out (the API key among them). Output is saved whole to
`.agent/out-NNN.txt` in the folder, and the model is shown its start and end. A command is
stopped after 60 seconds.

This is a filter on the text of a command, not a sandbox, and it has been wrong before. A
program you approve can do whatever your account can do, and a way of spelling a command that
the filter does not know will get past it. Use it on a folder you can afford to lose, not as
the only thing between an agent and your files. What the filter gives is that nothing runs unseen and the common ways of
doing damage are stopped before you are asked.

`examples/store_sales/` holds a small task for trying it: `make_data.py` writes a sales table
with known answers (kept out of the working folder), and `task.txt` is the task.

## Tools from MCP servers

`--mcp FILE` gives the agent the tools of other MCP servers beside its own, in either mode. The file has the form other
MCP clients use. The example server searches this project's own results:

```powershell
.venv\Scripts\python -m deep_research ask "What did this project's experiments find about the judge?" --mcp examples/mcp/mcp.json
```

A result is saved as a numbered source, so it can be cited, searched and checked like a web page. A tool that its server
does not mark as read-only needs your approval before it runs. A server does not see this program's API keys: it gets
only the variables its entry names, and `"${NAME}"` there stands for a variable of yours.

Starting a server runs the command in the file, with your account's rights, so name only servers you trust.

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

.venv-frameworks/Scripts/python examples/frameworks/mcp_check.py     # the MCP server; uses free scraped search
.venv-frameworks/Scripts/python examples/frameworks/run_all.py       # all three, a cent or so
```

What each run did, and what the frameworks do and do not give you compared with the loop
written here by hand, is in `results/frameworks.md`.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

The tests use scripted model replies and fake web tools, so they cost nothing. `tests/test_mcp.py` starts real server
processes; it is skipped where the `mcp` package is not installed.
