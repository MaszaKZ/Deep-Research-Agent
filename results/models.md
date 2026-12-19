# DeepSeek in place of Gemini, and the restructured loop (2026-12-19)

Three questions drawn at random (seed 2026) from those that finished on their own in the 25-question run, leaving out
`q18`, which had been used already: `q04`, `q11` and `q17`. One run each. Same judge as before (`openai/gpt-6.1-terra`). The Gemini column is the saved run of
`questions25.md`; it used the old prompt order and a cap of $0.30 a run, the DeepSeek runs a cap of $0.12.

| | gemini-3.8-flash | deepseek-v4.1-flash | deepseek, restructured loop |
|---|---|---|---|
| Cost per run | $0.200 | $0.098 | $0.081 |
| Input tokens read from the cache | not recorded | 44% | 38% |
| Steps per run | 10.7 | 19.3 | 19.0 |
| Sources read per run | 10 | 24 | 22 |
| Words per report | 1,909 | 3,506 | 3,204 |
| Coverage | 4.40 | 4.43 | 4.43 |
| Accuracy | 5.00 | 4.67 | 4.33 |
| Citations | 4.30 | 4.47 | 4.60 |
| Clarity | 4.30 | 4.37 | 4.57 |
| Structure | 4.30 | 4.37 | 4.17 |
| Statements supported (of 24) | 0.69 | 0.83 | 0.73 |
| Figures and dates found in sources | 0.82 | 0.96 | 0.98 |

**What it shows.** DeepSeek costs half as much and reads twice as many sources. Its accuracy score was lower both times
(4.67 and 4.33 against 5.00) and its other scores about the same. It is now the default for its cost
(`DR_AGENT_MODEL`). The restructured loop changed no score by more than three reports can resolve.

**Do not read the accuracy, clarity and structure rows.** On the Gemini reports and the references, other judges did
not clearly agree with this one on them (`judging.md`, made after this page). No other judge has scored a DeepSeek
report, so whether its accuracy is really lower is open. The rows that hold up are cost,
sources, citations, statements supported, and figures found in sources.

**The step limit may have shaped the DeepSeek reports.** Five of its six runs finished at step 19 and one stopped at the
limit of 20. The Gemini runs finished in 8 to 14 steps.

**What it does not show.** Three questions cannot tell apart differences of this size. Each accuracy mark lost is one
statement in one report. One of the three is doubtful: the judge marked "$0.10/cluster/hour = $73/month = $876/year" as
inconsistent, and the sums are right. DeepSeek's reports are also much longer, which a reader may not want.

**What the restructured loop is.** The loop holds no research rules; those moved to `modes.py`. The model is no longer
asked to write a "reason" with every action: the end of its own thinking is kept in its place. A fetch can say what it
is looking for, and the reader is told.

## The prompt cache

The history now comes before the notes and sources, so adding a note no longer makes the whole history new. Replayed on
44 saved runs, the text that repeats the start of the previous prompt went from 23% to 71%.

- **gemini-3.8-flash through OpenRouter read nothing from a cache**: 0 tokens in a full run and in six test calls, with
  and without a session ID.
- **deepseek-v4.1-flash did**: 34% of all the input in one run of `q18`, and 44% and 38% in the two sets of runs above.
  Nearly all of it is in the loop; in the `q18` run that was 65% of the loop's own input. At its prices this is worth
  about half a cent a run. Most of the saving is the model's lower price.

The six test calls were not saved, and the loop's share was worked out from a log kept outside the repository.

## Replies that ran out of room

DeepSeek reasons at length, and its reasoning counts against the output limit. Summaries of old steps had room for 600
tokens, and some came back empty. Such a reply is now asked for once more with twice the room, where before it was
asked for up to four times with the same limit, each one billed. Summaries have room for 6,000.

The runs above were made before a review of this code. It fixed, among other things, that a reply cut off after its room
had been doubled was paid for a third and fourth time, and that a summary that could not be made ended the research.

## A tool server of its own

Asked what this project's experiments found about the judge and the second iteration, with the example server
(`--mcp examples/mcp/mcp.json`), the agent used only the server's tools, in 7 steps for $0.012. It cited the result files
as numbered sources, and the three costs per run it reported match `earlier/iteration2.md`.

Cost of everything on this page: about $1.27.
