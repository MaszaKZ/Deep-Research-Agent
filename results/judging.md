# Can the judge be trusted? (2026-12-19)

No person has graded the reports. Two things stand in for that, and neither is as good: other models answering the
judge's questions about the same reports, and reports made worse by program. The main judge is openai/gpt-6.1-terra.

**In short.** The citation score holds up: every pair of judges agrees on it. The coverage score is rough, and misses
large cuts. On accuracy, clarity and structure no two of the three judges clearly agree. Do not read a difference
between two systems in those three.

## Other judges

The 25 reports of the 25-question run and the 5 Claude references, with the same list of what each answer must cover.

anthropic/claude-haiku-5.5 against openai/gpt-6.1-terra, 30 reports

| criterion | mean, main judge | mean, this one | within 0.5 | within 1 | same order (rank correlation) | 95% range |
|---|---|---|---|---|---|---|
| coverage | 4.13 | 4.20 | 70% | 97% | 0.64 | 0.37 to 0.79 |
| accuracy | 4.47 | 3.80 | 33% | 77% | 0.24 | -0.11 to 0.56 |
| citations | 4.61 | 4.25 | 60% | 83% | 0.58 | 0.28 to 0.80 |
| clarity | 4.16 | 4.73 | 50% | 87% | -0.06 | -0.42 to 0.33 |
| structure | 4.38 | 4.31 | 77% | 90% | 0.27 | -0.11 to 0.59 |

mistralai/mistral-small-2603 against openai/gpt-6.1-terra, 29 reports

| criterion | mean, main judge | mean, this one | within 0.5 | within 1 | same order (rank correlation) | 95% range |
|---|---|---|---|---|---|---|
| coverage | 4.16 | 4.89 | 45% | 69% | 0.34 | 0.06 to 0.60 |
| accuracy | 4.45 | 4.45 | 34% | 90% | -0.01 | -0.37 to 0.35 |
| citations | 4.63 | 4.69 | 100% | 100% | 0.82 | 0.62 to 0.92 |
| clarity | 4.16 | 4.33 | 76% | 97% | 0.21 | -0.13 to 0.53 |
| structure | 4.39 | 4.16 | 59% | 93% | -0.02 | -0.42 to 0.40 |

mistralai/mistral-small-2603 against anthropic/claude-haiku-5.5, 29 reports

| criterion | mean, claude-haiku-5.5 | mean, mistral-small-2603 | within 0.5 | within 1 | same order (rank correlation) | 95% range |
|---|---|---|---|---|---|---|
| coverage | 4.19 | 4.89 | 45% | 72% | 0.17 | -0.11 to 0.45 |
| accuracy | 3.76 | 4.45 | 48% | 66% | 0.20 | -0.19 to 0.55 |
| citations | 4.28 | 4.69 | 62% | 79% | 0.55 | 0.21 to 0.79 |
| clarity | 4.72 | 4.33 | 69% | 100% | 0.29 | -0.12 to 0.64 |
| structure | 4.30 | 4.16 | 62% | 90% | 0.39 | -0.01 to 0.70 |

"Within 0.5" can be high only because most scores lie close together. The rank correlation asks the harder question,
whether the two judges agree on which reports are better: 1 is the same order and 0 is no relation. The last column is
how far it moves when the same number of reports is drawn again from these. With 30 reports that is far, so two numbers
in this column should not be compared unless their ranges lie apart.

- **Citations** agree in all three pairs (0.55 to 0.82, every range above 0). Two of its three parts are counted by
  program, so part of this is built in.
- **Coverage** agrees with the main judge (0.64 and 0.34, both ranges above 0). Between the two others it may not
  (0.17, and the range includes 0).
- **Accuracy, clarity and structure**: all nine ranges include 0, so no agreement is shown. None is ruled out either.

This does not say that the main judge is the odd one: the other two agree with each other no better. The reports may be
too alike on these points to be put in an order. The main judge gave accuracy only 3, 4 or 5, with many ties, which
lowers any rank correlation. And it never scored the same report twice, so how far it agrees with itself is not known.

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

In bold: not noticed, as the fall is under 0.5. **About half a report can be cut without the coverage score showing it**
(it goes by paragraphs; 54% of the words of q05 were left, and 57% of q11). Four reports were planned; the cap was
reached during the second. The rows of q05 and q11 were not saved beside this table. `judge-check` now keeps every row
in `judge_check_rows.jsonl`.

The structure score falls when a report is scrambled, so it does see gross disorder. It is the smaller differences
between ordinary reports on which judges do not agree.

## What to rely on

1. What a program counts: the failure questions (`failures.md`), figures and dates found on the cited pages, citations
   to sources never read.
2. The statement check, which compares a statement with its source.
3. The citation score.

Cost: about $0.65. The two runs that were stopped early did not record theirs, so this is partly an estimate.
