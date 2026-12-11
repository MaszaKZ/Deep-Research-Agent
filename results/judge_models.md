# Choosing the judge model

`judge-check` on the run `20261210-230234` (Model Context Protocol question), 10 December 2026.
Each cell is the score on the original report, then on the damaged copy. One report, one run per
model, so the figures show direction, not precise size.

| damage | score it should lower | openai/gpt-4.1 | openai/gpt-6.2-sol | openai/gpt-6.1-terra |
|---|---|---|---|---|
| citations removed | citations | 5.0 -> 1.0 | 3.7 -> 2.3 | 4.3 -> 2.3 |
| second half removed | coverage | 4.3 -> 4.0 | 3.7 -> 3.0 | 4.0 -> 3.0 |
| order scrambled | structure | 5.0 -> 4.0 | 4.0 -> 1.7 | 4.0 -> 1.6 |
| numbers changed | statements supported | 0.88 -> 0.81 | 0.50 -> 0.44 | 0.62 -> 0.56 |
| cost of the check | | $0.09 | $0.16 | $0.09 |

On the undamaged report gpt-4.1 gave 5.0 for accuracy, citations, clarity and structure. The two
newer models gave lower scores with specific reasons that hold up when checked: the report says
"five iterations since the baseline" while its table counts the baseline as one of the five, and it
gives the date 9 December 2025 for the donation to the Agentic AI Foundation, citing a page in
which that date does not appear.

gpt-6.1-terra is the default: as sharp as gpt-6.2-sol here at about half the cost.

Not tried: any Claude model. The reference reports in `references/` were written by Claude, so a
Claude judge would be grading its own family's work.
