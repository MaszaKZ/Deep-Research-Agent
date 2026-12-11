# Iteration 1, 11 December 2026

Changes since the baseline: declared tool calls (fixes empty replies), a page reader that returns a digest, one gap review before finishing, a stricter writer instruction.
Reference scores are the baseline's; only the agent was rerun and rescored.

All reports

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 3.84 | 2.88 | 4.18 | 3.7 | 4.0 | 0.65 of 40 | 0 | 1230.2 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

The 5 questions with a claude report

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 3.84 | 2.88 | 4.18 | 3.7 | 4.0 | 0.65 of 40 | 0 | 1230.2 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

Share of claude's key points that the agent's reports also make: 0.48

Baseline agent row for comparison: coverage 4.18, accuracy 3.02, citations 4.06, clarity 3.42, structure 3.98, statements supported 0.62 of 40, key points shared with claude 0.48.

## What this round shows

| | Baseline | Iteration 1 |
|---|---|---|
| Cost per run | $0.069 | $0.122 |
| Steps per run | 9.4 | 11.2 |
| Sources read per run | 3.4 | 3.8 |

- No score changed by more than the measurement can resolve. Each rubric criterion is three or
  four yes/partly/no answers, so one changed answer on one report moves the five-report mean by
  about 0.13. Most differences from the baseline are one to three changed answers. Coverage is
  the exception: it fell on three questions (q01 5.0 to 4.6, q03 4.3 to 3.3, q04 5.0 to 4.7),
  about five part-answers in all, which one run of each question cannot tell from chance. The
  support figure has a standard error of about 0.08 at 40 statements.
- Empty model replies went from 0 to 7 a run (3, 2, 2, 7, 0) to none. That is the one result of this round that
  is not in doubt, and it came from declaring the tools, not from the other three changes.
- Four changes were made at once and each question was run once, so nothing here says which
  change did what, or how much two runs of the same agent differ.
- The gap review sent the agent back once in five runs.
- Cost per run rose by three quarters, mostly the page reader. That bought no measured gain.
- But the page reader was not working properly, which was found only later. 12 of this round's
  19 digests stop in the middle of a sentence, 9 of them at 30 words or fewer: the reader's
  output limit of 900 tokens included the model's own reasoning. So this round does not show
  what a working reader would do. It shows what a reader that returned a stub about half the
  time did.
