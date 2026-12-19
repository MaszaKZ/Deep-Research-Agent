Run: 20261210-230234-what-has-changed-in-the-model-context-pr

| damage | score it should lower | original | damaged | noticed |
|---|---|---|---|---|
| citations removed | citations | 4.5 | 1.0 | yes |
| second half removed | coverage | 4.3 | 3.3 | yes |
| order scrambled | structure | 4.0 | 1.7 | yes |
| numbers changed | statements supported | 0.56 | 0.0 | yes |

Made on 11 December 2026 with the redesigned judge (judge `openai/gpt-6.1-terra`, one report,
one run). A fall counts as noticed only if it is at least 0.5 on a 1 to 5 score, or 0.25 on the
share of statements supported.

What changed since the earlier result, kept in `earlier/judge_check_old.md`:

- "Numbers changed" is now judged on the statements whose numbers were changed, the same ones
  before and after. Before, a random sample of eight held only three of them.
- The statement check now looks for each date and figure in the whole text of the cited pages
  by program. A figure that is on no cited page, and that the judge did not find in its
  passages, makes the statement unsupported. Before, it cost half a mark whether the figure
  was right or wrong, and the same damage moved the score from 0.62 to 0.56.
- The rubric no longer asks yes/no questions that were never answered "yes". Citations are
  counted by program, sources are classified one by one, and a problem the judge reports
  counts only if the words it quotes are in the report.

This shows the judge reacts to four kinds of gross damage on one report. It does not show its
scores agree with a person's. Two more reports and two more judges are in `judging.md`, and the picture is less good.
