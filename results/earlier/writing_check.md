# Checking the draft against its sources: first trial

The code for this was removed on 2026-12-19, as it was never switched on; commit 9404dc6 is the last with it.

Tried on the five round-2 reports, without researching again (`python -m deep_research revise`).

## What was measured

| Measure | Result |
|---|---|
| Statements supported, round-2 reports, old checker (3,600 characters of source per statement) | 0.60 of 40 |
| The same reports and sample, fixed checker (12,000 characters) | 0.62 of 40 (11 supported, 28 partly, 1 not) |
| Cited lines the model check reached before its spending cap | 57 of 171 |
| Of those 57: rewritten / removed | 36 / 6 |
| Cost of the model check, capped at $0.30 a report | $1.28, with two thirds of the lines unchecked |
| Dates and specific figures in cited lines found on a cited page (program count, whole page, every line) | baseline 112 of 121 (0.93), round 1 178 of 182 (0.98), round 2 144 of 153 (0.94) |
| Control: the same count against the pages of a different question | baseline 0.04, round 1 0.15, round 2 0.31 |
| Not found on any cited page | baseline 9, round 1 4, round 2 9 (7 figures, 2 dates) |

## What it shows

- Showing the judge more of each source did not change the support score, so missed passages
  were not the main reason statements come out "partly".
- In each round, between 4 and 9 dates and figures in five reports are on none of the pages
  cited for them. That is a floor, not the number invented: the control shows that a figure is
  "found" on an unrelated page up to 31% of the time, so some of those counted as found are
  chance matches. An earlier version of this file said invented figures were "rare, about
  ten in five reports". That was not supported: it counted names matched as bare words, which
  are found almost anywhere, and it did not check the day of a date.
- Most of what the judge marks down is not a figure at all but a reason, a relation or an
  attribution that the page does not state, which a program cannot count.
- The model check does catch real additions (a protocol detail, a product name and a date that
  the cited page does not contain). On long pages it also took out detail the page does give
  (a model number the page uses 14 times), because it is shown only part of a long page.
- It reached a third of the cited lines for $1.28 over five reports, so checking a whole
  report would cost several times the $0.07 to $0.22 the research itself costs. It was off by
  default (`DR_CHECK_REPORT=1` turned it on).

The revised reports were not scored. They are in each run folder as `report_checked.md`, with
the changes in `revisions.json`. (When this trial was run, `revise` wrote over `report.md` and
the files were put back by hand; until it was removed it then wrote `report_checked.md` itself.)
