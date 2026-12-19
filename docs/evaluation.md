# How the reports are scored

```powershell
.venv\Scripts\python -m deep_research run --limit 5     # agent reports for queries.jsonl
.venv\Scripts\python -m deep_research judge --limit 5   # scores, written to results/
.venv\Scripts\python -m deep_research check             # the failure questions, scored by program, free
.venv\Scripts\python -m deep_research judges            # the judge against other judging models (--models asks more)
.venv\Scripts\python -m deep_research judge-check       # does the judge notice a damaged report? (--run for several)
.venv\Scripts\python -m deep_research queries --n 10    # add generated questions
```

The set has 50 questions. 25 are open research questions of five kinds, read by the judge. 25
(`f01` to `f25`) each test one way an agent goes wrong, and have an answer a program can look for:
a false premise, nothing to find, one exact figure, two things to look up, and an answer that has
changed over time. The agent answered all 25 (`results/failures.md`), so they are too easy to tell
good agents apart; they are there to catch one that starts to get plain facts wrong.

- **Counted by program (free):** words, citations, sources read and cited,
  citations to sources never read, paragraphs with no citation.
- **Statement support:** a sample of cited statements, table rows included, is
  checked against the saved text of the source each one cites. A statement that
  cites only sources the run never read counts as unsupported. This is the
  hallucination measure.
- **Rubric:** a judging model (a different model from the agent) reads the report, but is
  never asked for a score. It answers specific questions: is each part of the question
  answered, does the report open with a direct answer, is each heading followed by its own
  content, and so on. The program turns the answers into 1 to 5 scores for coverage,
  accuracy, citations, clarity and structure. Asked for scores directly, the model gave
  nearly everything top marks.
- **Against other systems:** save a report from Gemini or ChatGPT deep research
  for the same question as `references/<id>/<name>.md`. It gets the same rubric
  scores, and the judge counts how many of its key points the agent also makes.
- **Checking the judge against other models:** `judges` has other models answer the same
  questions about the same reports, and shows how often their scores are close and whether
  they put the reports in the same order.
- **Checking the judge against damage:** `judge-check` damages a report by program in four
  ways (citations removed, second half removed, order scrambled, numbers changed) and shows
  whether the score each should lower falls by a real margin. The saved result
  (`results/judging.md`) covers three reports.

## What the scores cannot tell you

These limits were found by review, and the results in `results/` should be read with them.

- **No person has graded any report.** What stands behind the judge is other models' scores and
  damage made by program (`results/judging.md`).
- **Only the citation score holds up well.** On accuracy, clarity and structure no two of three
  judges clearly put the reports in the same order. When half of a report was cut, the coverage
  score fell by less than 0.5 in two of three reports, too little to count as noticed.
- **Five questions, one run each, cannot show a modest change.** One changed answer on one
  report moves a five-report mean by about 0.13, which is the size of most differences between
  the rounds in `results/earlier/`.
- **The statement check sees passages, not always the page**, and a statement comes out
  "partly" whether its unmentioned detail is right or wrong. About 70% of sampled statements
  are "partly".
