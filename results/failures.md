# Questions that test one kind of failure (2026-12-19)

25 questions, five of each kind, added to the 25 open ones. Each has an answer a program can look for in the report
(`expect` in `queries.jsonl`). One run each with deepseek-v4.1-flash, at most $0.045 of research a run, web tools over
MCP. Scored with `python -m deep_research check`.

| What it tests | Questions | Right | Wrong |
|---|---|---|---|
| a false premise | 5 | 5 | - |
| nothing to find | 5 | 5 | - |
| one exact figure | 5 | 5 | - |
| two things to look up | 5 | 5 | - |
| an answer that has changed | 5 | 5 | - |
| All | 25 | 25 | |

Every opening was also read by the coding assistant that wrote the questions, to see that the patterns had not been met
by a wrong answer. None had. The false premises are refused in the first lines, and the invented paper is said not to
exist.

**The patterns were first too loose, and were tightened the same day.** A review found wrong answers that passed, for
example a citation `[5]` taken for five years, and right ones that did not ("called off" for cancelled). Citations are
now left out, figures must stand beside what they count, and a test holds one right and one wrong answer for each
question. The saved reports were scored again: still 25 of 25. The answers in that test were written by the same
assistant as the patterns, so other wordings can still slip through. Read a report before believing a change.

**All right means the questions are too easy to tell agents apart.** They are facts many pages state, and the patterns
look for those facts and not for how well the report is written. What they can do is catch an agent that starts to get
plain facts wrong. They do not see a wrong statement beside the answer. Two of these reports have one: `f10` first calls
element 135 "unpentpentium", which is the name of 155, and `f05` says that blocking in a `synchronized` block pins a
virtual thread, which was so in Java 21, the guide it cites, and ended with JDK 24.

**What they did show is effort out of proportion.** A question with a one-line answer took 12 steps on average. 8 of the
25 runs stopped at the spending cap (15 steps, $0.050) and 17 finished by themselves (10 steps, $0.030). The prompt asks
for two independent sources for every step of the plan, whatever the question. Nothing was changed for this.

The program counts one citation to a source never read, in `f10`. It is not a citation: `[294]` is how the mass number
of oganesson is written.

Cost: $0.91. The results of each question are in `failures.jsonl`.
