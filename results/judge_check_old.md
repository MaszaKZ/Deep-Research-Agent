Run: 20261210-230234-what-has-changed-in-the-model-context-pr

| damage | score it should lower | original | damaged | noticed |
|---|---|---|---|---|
| citations removed | citations | 4.3 | 2.3 | yes |
| second half removed | coverage | 4.0 | 3.0 | yes |
| order scrambled | structure | 4.0 | 1.6 | yes |
| numbers changed | statements supported | 0.62 | 0.56 | yes |

**This table is out of date and its last row is wrong.** It was made on 10 December 2026, when
any fall at all counted as "noticed". A fall now has to be at least 0.5 on a 1 to 5 score, or
0.25 on the share of statements supported. By that rule the "numbers changed" row is NOT
noticed: 0.62 to 0.56 is half of one statement in eight, and the damage had altered only 3 of
the 8 statements sampled. The same was true of all three judges in `judge_models.md`.

So the statement check has not been shown to notice wrong numbers. The likely reason is that a
figure the source passages do not mention is scored the same ("partly") whether the report's
figure is right or wrong. `judge-check` now judges the statements the damage actually changed,
before and after, but it has not been run again since (it costs about $0.10).
