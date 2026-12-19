# Digests that lost details (2026-12-19)

The agent reads a page through a digest made by a model. A live run on a question about the Model Context Protocol
reported that its sources do not explain the `input_required` state of a task. The page it cites does. The reader was
shown that part of the page. It was told to write at most 350 words whatever the length of the page, dropped the state
and did not say so, and the report took the silence of the digest for silence of the page.

## What was changed

- The length a digest may have grows with the text the reader is shown: 350 words up to about 7,700 characters, 900
  from 19,800 (`DIGEST_WORDS` in `config.py`).
- A digest ends with a line that names what it left out.
- The writer may say that a source does not cover something only if a search of the page showed it.
- The summary of old steps is made from whole digests. It was made from the first 3,000 characters of a step, so of
  three pages read in one step it mostly saw the first.

## Did it help

One long page from each of eight other questions, drawn at random from saved runs, and the tasks page twice. From the
text the reader is shown, a judge (claude-haiku-5.5) first listed up to 15 details the question needs, and then said
which of them each digest states, without being told which digest was old. The "Left out" line was removed before that.

| | Old | New |
|---|---|---|
| Details kept, eight other pages (119) | 82 (69%) | 102 (86%) |
| Details kept, tasks page, two tries (30) | 23 | 30 |
| Words per digest, eight other pages | 342 | 772 |

No page came out worse. Five details that the old digests had are missing from the new ones, so a digest still drops
things. The old instructions kept `input_required` in one of the two tries, so part of this is chance.

**What it costs.** Longer digests stay in the history for several steps. Worked out from 26 finished runs, the input
would have been 16% larger on the failure questions and 22% larger on the live one, and the digests themselves are more
output. The next section has the cost of one whole run.

## The same question again

| | Before | After |
|---|---|---|
| Cost | $0.075 | $0.094 |
| Input tokens | 407,063 | 495,344 |
| Output tokens | 60,257 | 88,971 |
| Steps | 19 | 18 |
| Sources read | 26 | 31 |
| Words in the report | 2,517 | 1,664 |
| Figures and dates found in the sources | 68 of 74 | 54 of 54 |
| Entries of the official changelog covered | 24 of 24 | 22 of 24 |

The new report names all five states of a task, and the two other errors of the first report are not in it. It has
errors of its own, found by comparing it with the specification:

- It says any request can be made a task. Only three kinds can.
- It says every elicitation request must include `mode`. It may be left out in form mode, and the digest said so.
- It calls batch requests and protected resource metadata new in this version. The first was removed and the second
  required in the version before.

So the detail this was about is no longer lost, and the report is not free of errors. One run of each does not show which
version writes better reports: the second also chose other pages.

Since then each report is also checked against its pages before it is kept ([report_check.md](report_check.md)).

**What it does not fix.** Of a page over 20,000 characters the reader still sees only the opening and the passages
nearest the question, and the fetch says so. Two other errors in the same report (an old rule called new, a duty given to
the wrong kind of server) were not caused by a digest. The comparison is one try a page, with one judge.

Cost: $0.06 for the comparison and $0.17 for the two runs. The rows, with every digest and detail, are in `digests.jsonl`.
