# Baseline, 11 December 2026

Agent: google/gemini-3.8-flash, at most 20 steps. Judge: openai/gpt-6.1-terra. Reference: one Claude research report per question.
Five questions (queries.jsonl q01-q05), one run each.

All reports

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 4.18 | 3.02 | 4.06 | 3.42 | 3.98 | 0.62 of 40 | 0 | 1421.4 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

The 5 questions with a claude report

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 4.18 | 3.02 | 4.06 | 3.42 | 3.98 | 0.62 of 40 | 0 | 1421.4 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

Share of claude's key points that the agent's reports also make: 0.48
