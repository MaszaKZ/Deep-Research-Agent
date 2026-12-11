# Checking the draft against its sources: first trial

Tried on the five round-2 reports, without researching again (`python -m deep_research revise`).

## What was measured

| Measure | Result |
|---|---|
| Statements supported, round-2 reports, old checker (3,600 characters of source per statement) | 0.60 of 40 |
| The same reports and sample, fixed checker (12,000 characters) | 0.62 of 40 (11 supported, 28 partly, 1 not) |
| Cited lines the model check reached before its spending cap | 57 of 171 |
| Of those 57: rewritten / removed | 36 / 6 |
| Cost of the model check, capped at $0.30 a report | $1.28, with two thirds of the lines unchecked |
| Figures, dates and names in cited lines found in the cited pages (program count, whole page, every line) | baseline 0.86, round 1 0.89, round 2 0.87 |
| Of the 110 not found in round 2 | 100 names (many are the report's own headings and labels), 8 figures, 2 dates |

## What it shows

- Showing the judge more of each source did not change the support score, so missed passages
  were not the main reason statements come out "partly".
- Invented figures and dates are rare: about ten in five reports by exact match on the whole page.
  What the judge marks down is mostly a reason, a relation or an attribution that the page does
  not state, which a program cannot count.
- The model check does catch real additions (a protocol detail, a product name and a date that
  the cited page does not contain). On long pages it also took out detail the page does give
  (a model number the page uses 14 times), because it is shown only part of a long page.
- At $0.25 to $0.40 a report it costs more than the research. It is off by default
  (`DR_CHECK_REPORT=1` turns it on).

The revised reports were not scored. They are kept as `report_checked.md` in each run folder,
with the changes in `revisions.json`.
