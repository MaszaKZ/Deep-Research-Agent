# Results

| File | Question it answers |
|---|---|
| [models.md](models.md) | Which model runs the agent, what a run costs, and how much the prompt cache saves |
| [failures.md](failures.md) | Does it get plain facts right, refuse false premises and admit what cannot be found? 25 questions scored by program (`failures.jsonl`) |
| [questions25.md](questions25.md) | How good are its reports on 25 open questions? Made with the earlier model, gemini-3.8-flash (`scores.jsonl`, tables in `summary.md`) |
| [judging.md](judging.md) | Can the judge behind those scores be trusted? Other judges and damaged reports (`judges.jsonl`, `judge_check.md`) |
| [digests.md](digests.md) | What does the agent lose by reading pages through digests? (`digests.jsonl`) |
| [report_check.md](report_check.md) | Does checking the report against its sources remove errors? (`report_check_readers.jsonl`, `report_check_lines.jsonl`) |
| [frameworks.md](frameworks.md) | The same small task in LangGraph, CrewAI and the OpenAI Agents SDK |

`parts.json` holds what a complete answer to each open question must cover, so that every judge is given the same list.

`earlier/` keeps the first rounds of December 2026. They used other rubrics and an earlier judge, so their scores cannot
be compared with the ones above: `baseline.md`, `iteration1.md` and `iteration2.md` (five questions each),
`judge_models.md` (how the judge was chosen), `judge_check_old.md`, and `writing_check.md` (a check of drafts against
their sources, since removed).
