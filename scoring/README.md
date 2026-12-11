# Scoring the reports yourself

Ten reports are in this folder: for each of the five questions in `queries.jsonl`, the agent's
report (`q01_agent.md`) and the reference written by Claude (`q01_claude.md`).

Read each one and give it a whole number from 1 (poor) to 5 (excellent) on each line of
`human_scores.csv` in the project folder, which already has a row for every report:

| Column | What to judge |
|---|---|
| coverage | Does it answer every part of the question, with substance? |
| accuracy | Is it free of contradictions, of statements you know to be false, and of figures or dates that change between mentions? |
| citations | Do substantive claims carry a citation, to a listed source that suits the claim? |
| clarity | Can a general reader follow each paragraph on one reading? |
| structure | Does it open with a direct answer, and does each heading hold what it promises, in a sensible order? |

The five agent reports are from the 25-question run on the final agent (`results/questions25.md`);
none is cut off.

Score before looking at the judge's scores in `results/summary.md`. A row left blank is skipped,
so you can score a few and stop. Then:

```
python -m deep_research agreement
```

prints, for each criterion, how far the judge's scores are from yours.
