# 25-question run on the final agent

The agent's model in these runs was google/gemini-3.8-flash. The default has since changed (`models.md`).

The agent after the review fixes (declared tools, search through the OpenRouter web plugin, page reader
that covers long documents, cut-off reports detected, finish rules off), scored by the redesigned judge
(`openai/gpt-6.1-terra`). One run per question, all 25 questions. `q25` was run separately after the batch spending caps
stopped the first two batches.

## Runs

| | |
|---|---|
| Reports | 25 (23 finished by the agent's own choice; `q22` and `q23` wrote their report when they reached the $0.30 run cap) |
| Reports cut off, digests cut off | 0, 0 |
| Searches | 147: 146 answered by the search API, 1 by the scraped fallback |
| Sources read per question | 3 to 14, median 8 |
| Steps per question | median 12 |
| Notes refused for citing an unread source | 19 |
| Cost | $5.34 for the runs ($0.21 a run), $1.49 for judging 30 reports |

## Scores

All reports

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | figures and dates found in sources | citations to unread sources | cut off | words |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 25 | 4.04 | 4.44 | 4.56 | 4.18 | 4.33 | 0.61 of 200 | 0.86 | 0 | 0 | 1607.32 |
| claude | 5 | 4.56 | 4.6 | 4.9 | 4.06 | 4.62 | - | - | - | 0 | 1426.6 |

The 5 questions with a claude report

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | figures and dates found in sources | citations to unread sources | cut off | words |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 3.98 | 4.8 | 4.52 | 3.82 | 4.36 | 0.69 of 40 | 0.90 | 0 | 0 | 1678.0 |
| claude | 5 | 4.56 | 4.6 | 4.9 | 4.06 | 4.62 | - | - | - | 0 | 1426.6 |

Share of claude's key points that the agent's reports also make: 0.54

Statement verdicts over the 200 sampled statements: 75 supported, 93 partly, 32 not supported.

By use case (agent, rubric means):

| use case | reports | coverage | accuracy | citations | clarity | structure |
|---|---|---|---|---|---|---|
| survey of a technical field | 5 | 4.36 | 4.40 | 4.68 | 3.72 | 4.14 |
| comparison of options for a decision | 5 | 3.76 | 4.60 | 4.36 | 4.24 | 4.32 |
| recent developments on a topic | 5 | 3.96 | 4.60 | 4.68 | 4.18 | 4.20 |
| explanation of how something works | 5 | 4.54 | 4.40 | 4.68 | 4.26 | 4.50 |
| figures and trends from several sources | 5 | 3.60 | 4.20 | 4.38 | 4.50 | 4.50 |

## What this does and does not show

- The mechanical faults the reviews found are gone in this run: no cut-off report or digest, no citation
  to an unread source, search answered every time.
- The weakness that every earlier round showed is unchanged: 38% of sampled statements are fully
  supported by the source they cite, 46% partly, 16% not. The agent still writes beyond its sources.
- Coverage is the weakest rubric score, lowest on comparisons and on questions that need figures from
  several named sources. Both runs that hit the spending cap are of that last kind.
- On the five questions with a Claude reference the agent is behind on coverage (3.98 against 4.56) and
  makes 54% of the reference's key points. Five questions, one run each: differences of a few tenths are
  within noise.
- These scores are not comparable with `baseline.md`, `iteration1.md` or `iteration2.md`: the judge, the
  rubric and the agent all changed.
- The accuracy score is coarse. It rests on two checks, took only the values 3, 4 and 5 here, and no
  longer asks the judge what it knows to be false, so it measures internal consistency, not truth.
- The judge is validated against deliberately damaged reports only (`judge_check.md`). No human scores
  exist yet, and the rubric's scales are choices made without them.
- The 20 new questions have no reference reports.
