# Checking the report against its sources (2026-12-19)

A report could be wrong about something its own sources say correctly, with a citation beside it. The agent now checks
each cited line against the pages before the report is kept ([how](../docs/how_it_works.md#how-the-report-is-checked)).

**In short:** careful readers find about a third fewer mistakes after the check. It does not end them.

## What careful readers find

For each report, one reader got the draft and another the corrected report, with the saved pages. Neither was told that
there were two versions. Each looked up every cited claim in the whole pages, 125 to 355 claims a report. The readers were
models (Claude agents), not people. "Serious" means that someone would come away with a false fact.

| Report, made by the agent as it now is | Version of the check | Problems before | after | Serious before | after |
|---|---|---|---|---|---|
| Vector databases compared | current | 28 | 19 | 15 | 11 |
| Malaria vaccine rollout | current | 13 | 10 | 3 | 5 |
| Four launch vehicles | second | 15 | 7 | 10 | 2 |
| PISA scores of five entities | second | 5 | 3 | 4 | 3 |
| Irrigation methods | first | 16 | 10 | 4 | 4 |

- **The two reports of the current version are the fair test:** 41 problems before and 29 after, in about 610 claims, so about
  one claim in twenty is still at fault. Nothing was changed after they were read, apart from the writer's second try below.
- **Two readers do not agree on what is serious.** The five serious problems left in the malaria report were all in the draft too.
  Its reader passed over one, and called another not serious.
- **The earlier versions added errors of their own.** On the irrigation report the first one reversed a correct statement: it was
  shown a table of 2014 costs without the sentence that said the 2018 costs turn the order round. Three of the four serious
  problems left there were in lines it had changed. On the PISA report the second one put changes since 2018 in place of correct
  changes since 2012. The current version was built to stop both, and repeats neither on those drafts.

## What a judge finds in the changed lines alone

Five saved reports not used while the check was built (second version): 144 cited lines, 61 changed. A model that did not check
them, gemini-3.8-flash, compared each changed line before and after, without being told which was which, with the cited pages.

| 61 changed lines | Before | After |
|---|---|---|
| Says something its sources contradict or do not state | 45 | 0 |
| More faithful to the sources (2 the same) | 0 | 59 |
| Reads better (28 the same) | 2 | 31 |

This says that what the check changes, it changes for the better. It says nothing about what it misses, which is what the
readers' table shows. The answers to 14 of the failure questions, corrected by one version or another, are all still right.

## What it costs

$0.11 to $0.23 for a report on an open question, and up to about a minute and a half. The research costs about $0.07 to
$0.13, so a whole run now costs $0.19 to $0.32. The cap is $0.30 a report; a line it does not reach stays as it was and is counted in `run.json`.

## What made the difference

A first attempt in early December was removed ([writing_check.md](earlier/writing_check.md)). It ran out of money after a third of
the lines, and it took out details the page does give. What changed since:

- **The checking model reasons little.** On one report with a cap of $0.12, gemini-3.8-flash and the agent's own model left 6
  and 13 of 36 lines unchecked. claude-haiku-5.5 with low effort did all 36 for $0.06.
- **Whole pages settle a doubt, not fragments.** This was the largest step. Of 58 cited lines of the irrigation report, 26 were
  changed with fragments and 13 with whole pages.
- **The program limits what may change.** A change in a sentence no settled doubt is about is undone. A contradiction needs the
  source's own words. A figure may come in only from such a quotation.
- **The report's own reasoning is left alone.** A sentence that cites nothing is not taken out because no page says it.

## What it does not fix

- **What the checker does not doubt.** Most of what is left is of this kind: a comparison of several sources, "the only", "the
  fastest", or a figure given without its condition.
- **A source that is wrong.** The check compares a report with its sources and no more.

## Another fault found on the way

The malaria run ended without a report: the writer spent all its room on thinking, twice, and the notes were returned instead.
It is now asked once more, to think less. Written again from the saved steps, the report came at the first try, so the new step
has been seen to work only in a test.

Building and measuring the check cost about $8.10. The readers' lists are in `report_check_readers.jsonl`, and the 61 lines with
each doubt and the judge's reasons in `report_check_lines.jsonl`.
