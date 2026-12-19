# Deep research agent, built from scratch

An agent that researches a question on the web and writes a cited report, written without an agent framework, and the
tools to measure how good its reports are. Coursework for lecture 4.4 (LLM agents).

1. **It plans.** The model writes a research plan, and you confirm or change it.
2. **It researches in a loop.** Each turn the model sees the plan, its history, its notes and its sources, and takes one
   action: search the web, read pages, search a page it has read, or finish.
3. **It writes** a report in which each claim carries the number of its source.
4. **It checks** each cited line against the pages it cites, and corrects what they do not bear out.

The loop knows nothing about research. A kind of work is a class with its own prompts and tools (`modes.py`): research
is one, and work in a folder with a terminal is another.

## Results in short

| | |
|---|---|
| Plain facts, false premises, things that cannot be found | 25 of 25 questions right. They are too easy to tell good agents apart ([failures.md](results/failures.md)) |
| Does the check of the report work? | In part. On two new questions, careful readers found 41 mistakes before it and 29 after, in about 610 claims ([report_check.md](results/report_check.md)) |
| Cost of a run | $0.19 to $0.32 for a research question with deepseek-v4.1-flash, of which about $0.10 is the research ([models.md](results/models.md)) and the rest the check |
| Statements fully supported by the source they cite | 38% of 200 in the last full run of 25 questions, 46% partly, 16% not. That was the earlier model, before the check existed ([questions25.md](results/questions25.md)) |
| Can the scores be trusted? | The citation score, yes. Accuracy, clarity and structure, no: three judges do not clearly agree ([judging.md](results/judging.md)) |

**The main weakness is still in the writing.** About one claim in twenty is not quite what its source says, mostly where several
sources are compared or a condition is left out. [report_check.md](results/report_check.md) has what is left.

## Setup and use

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:OPENROUTER_API_KEY = "<key>"
.venv\Scripts\python -m deep_research ask "your question"
```

A run stops when the model is done, after 20 steps, or at $0.30 of research (`--max-steps`, `--max-usd`). The check of the
report may add up to $0.30. The report and
everything behind it are saved under `runs/`.

| Command | What it does |
|---|---|
| `ask "question"` | Plan, confirm, research, report |
| `ask "question" --mcp FILE` | The same, with the tools of other MCP servers as well ([how](docs/mcp_and_frameworks.md)) |
| `task "what to do" --dir FOLDER` | Work in a folder with a terminal. Commands that change things ask you first ([how](docs/task_mode.md)) |
| `run`, `judge`, `check`, `judges`, `judge-check` | Run the question set and score the reports ([how](docs/evaluation.md)) |

## Where things are

| Path | What it holds |
|---|---|
| `deep_research/agent.py`, `modes.py`, `prompts.py` | The loop, the kinds of work, and every prompt |
| `deep_research/memory.py` | History, summaries of old steps, notes |
| `deep_research/tools.py`, `web_mcp.py` | Search, fetch and find in page; the MCP server they run behind |
| `deep_research/mcp_client.py`, `mcp_server.py` | Using other MCP servers; offering these tools to other programs |
| `deep_research/terminal.py`, `permissions.py` | The terminal of task mode, and what a command may do |
| `deep_research/check.py` | The check of the report against its sources |
| `deep_research/llm.py`, `config.py` | The model's API with costs and caps; settings |
| `deep_research/evals.py`, `judge.py`, `verify.py`, `damage.py` | Running the question set, scoring reports, checking the judge |
| `queries.jsonl`, `references/` | 50 questions; reports by another system for five of them |
| `results/` | What was measured, with an [index](results/README.md) |
| `examples/` | An MCP server, the same task in three frameworks, a task for the terminal |
| `tests/` | Offline tests |

[docs/how_it_works.md](docs/how_it_works.md) explains the loop, the tools and how the context is kept small.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

They use scripted model replies and fake web tools, so they cost nothing. `tests/test_mcp.py` starts real server
processes, and is skipped where the `mcp` package is not installed.
