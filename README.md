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

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

The tests use scripted model replies and fake web tools, so they cost nothing.
