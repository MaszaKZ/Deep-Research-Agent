# Can the judge be trusted? (2026-12-19)

No person has graded the reports. Two things stand in for that, and neither is as good: other models answering the
judge's questions about the same reports, and reports made worse by program. The main judge is openai/gpt-6.1-terra.

**In short.** The citation score holds up. The coverage score is rough, and misses large cuts. The accuracy, clarity
and structure scores are this one model's opinion: other judges do not put the reports in the same order. Do not read a
difference between two systems in those three.

## Other judges

The 25 reports of the 25-question run and the 5 Claude references, with the same list of what each answer must cover.

anthropic/claude-haiku-5.5 against openai/gpt-6.1-terra, 30 reports

| criterion | mean, main judge | mean, this one | within 0.5 | within 1 | same order (rank correlation) |
|---|---|---|---|---|---|
| coverage | 4.13 | 4.20 | 70% | 97% | 0.64 |
| accuracy | 4.47 | 3.80 | 33% | 77% | 0.24 |
| citations | 4.61 | 4.25 | 60% | 83% | 0.58 |
| clarity | 4.16 | 4.73 | 50% | 87% | -0.06 |
| structure | 4.38 | 4.31 | 77% | 90% | 0.27 |

mistralai/mistral-small-2603 against openai/gpt-6.1-terra, 29 reports

| criterion | mean, main judge | mean, this one | within 0.5 | within 1 | same order (rank correlation) |
|---|---|---|---|---|---|
| coverage | 4.16 | 4.89 | 45% | 69% | 0.34 |
| accuracy | 4.45 | 4.45 | 34% | 90% | -0.01 |
| citations | 4.63 | 4.69 | 100% | 100% | 0.82 |
| clarity | 4.16 | 4.33 | 76% | 97% | 0.21 |
| structure | 4.39 | 4.16 | 59% | 93% | -0.02 |

"Within 0.5" can be high only because most scores lie close together. The last column asks the harder question, whether
the two judges agree on which reports are better: 1 is the same order and 0 is no relation.

- **Citations** agree best (0.58 and 0.82). Two of its three parts are counted by program, so part of this is built in.
- **Coverage** agrees somewhat (0.64 and 0.34).
- **Accuracy, clarity and structure** hardly agree at all (between -0.06 and 0.27).

deepseek-v4.1-flash was tried as a third judge and stopped: on most reports it used 16,000 tokens reasoning and
answered nothing.

## Damaged reports

Each report is damaged in four ways, and the score that should fall is compared. `q05` and `q11` are new, drawn at
random. The first is the report of `judge_check.md`.

| Damage | Score it should lower | First report | q05 | q11 |
|---|---|---|---|---|
| Citations removed | citations | 4.5 to 1.0 | 4.4 to 1.0 | 4.1 to 1.0 |
| Second half removed | coverage | 4.3 to 3.3 | **4.0 to 4.0** | **3.7 to 3.3** |
| Order scrambled | structure | 4.0 to 1.7 | 4.2 to 2.6 | 4.1 to 3.2 |
| Numbers changed | statements supported | 0.56 to 0.0 | 0.81 to 0.0 | not reached |

In bold: not noticed, as the fall is under 0.5. **Half a report can be cut without the coverage score showing it.** Four
reports were planned; the cap was reached during the second.

The structure score falls when a report is scrambled, so it does see gross disorder. It is the smaller differences
between ordinary reports on which judges do not agree.

## What to rely on

1. What a program counts: the failure questions (`failures.md`), figures and dates found on the cited pages, citations
   to sources never read.
2. The statement check, which compares a statement with its source.
3. The citation score.

Cost: about $0.65. The two runs that were stopped early did not record theirs, so this is partly an estimate.
