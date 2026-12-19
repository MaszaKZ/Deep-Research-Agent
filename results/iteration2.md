# Iteration 2, 11 December 2026

Changes since iteration 1: one fetch reads up to three pages; finish is refused while a plan step has fewer than two sources read; the reader sees 20,000 characters instead of 60,000.
Reference scores are the baseline's; only the agent was rerun and rescored.

All reports

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 3.86 | 3.02 | 4.06 | 3.0 | 4.04 | 0.60 of 40 | 0 | 1314.2 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

The 5 questions with a claude report

| system | reports | coverage | accuracy | citations | clarity | structure | statements supported | citations to unread sources | words |
|---|---|---|---|---|---|---|---|---|---|
| agent | 5 | 3.86 | 3.02 | 4.06 | 3.0 | 4.04 | 0.60 of 40 | 0 | 1314.2 |
| claude | 5 | 4.56 | 3.4 | 4.32 | 3.14 | 4.4 | - | - | 1426.6 |

Share of claude's key points that the agent's reports also make: 0.51

Iteration 1 agent row for comparison: coverage 3.84, accuracy 2.88, citations 4.18, clarity 3.70, structure 4.00, statements supported 0.65 of 40, key points shared with claude 0.48.

## What this round shows

| | Baseline | Iteration 1 | Iteration 2 |
|---|---|---|---|
| Cost per run | $0.069 | $0.122 | $0.221 |
| Steps per run | 9.4 | 11.2 | 17.0 |
| Sources read per run | 3.4 | 3.8 | 9.6 |

- The agent read nearly three times as many sources and cost three times the baseline. No
  score moved by more than the measurement can resolve (see iteration1.md for why differences
  of this size are noise).
- About half the digests the agent was given were stubs. 22 of this round's 48 digests stop in
  the middle of a sentence (one reads, in full, "This is a research paper (arXiv preprint
  arXiv:2501.12948v1) published by DeepSeek-AI on 22"). Five sources cited in the reports had
  only such a stub and were never opened again. "Read three times as many sources" therefore
  overstates what the agent actually took in, and this round cannot show whether reading more
  helps.
- One of the five reports is damaged. The q05 report stops in the middle of a sentence at 622
  words ("... DeepSeek R1 at **$0.55 input / $2.19"): the model reached its output limit and
  nothing checked for that. It was scored as if complete. It is part of this round's low
  clarity (3.0) but not all of it: without q05 the mean is 3.18, against 3.70 in iteration 1,
  because one clarity check (are terms explained) flipped on three other reports. The same file was put in `scoring/q05_agent.md`, since removed.
- The rule that finish is refused until every plan step has two sources counts labels, not
  evidence: it applies to steps that need no sources, and a page read for one step cannot count
  for another. In q01 it sent the agent back at step 17 to fetch one abstract page.
- In these runs the agent often wrote a note citing a page in the same step that fetched it,
  before reading it. 22 such notes were refused over the five runs, but the refusal repeated
  their text into the history, and at least one invented detail reached a report that way
  (q01: "cross-entropy loss [5]", which source 5 does not contain).

After this round: both finish rules are off by default; the reader has room to finish and a
digest that is still cut is thrown away in favour of the page's own text; a report cut at the
output limit is asked for again and marked if still cut; refused notes are no longer repeated
into the history; and scoring counts reports that are marked incomplete or look cut off. None
of these changes has been run against a model yet: every saved run predates them.
