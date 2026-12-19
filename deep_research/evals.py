"""Run the agent over a set of questions, score the reports, and compare.

Files, all under the project folder:
  queries.jsonl                 one {"id", "use_case", "question"} per line; with "expect" as well,
                                the question tests a kind of failure and a program scores it
  runs/<id>/report.md           the agent's report for that question
  references/<id>/<name>.md     a report on the same question from another
                                system (for example Gemini or ChatGPT deep
                                research), pasted in by hand
  results/scores.jsonl          one line per (question, system)
  results/summary.md            the tables
  results/failures.jsonl        the failure questions, scored by program
  results/judges.jsonl          the same reports scored by other judging models

One question failing does not stop the others, and each score is saved as soon
as it exists."""
import json
import random
import re
import shutil

from . import config, judge, llm, prompts
from .agent import Agent
from .memory import CITATION
from .tools import WEB, Workspace, write_text
from .verify import grounding

USE_CASES = ["survey of a technical field", "comparison of options for a decision",
             "recent developments on a topic", "explanation of how something works",
             "figures and trends that need numbers from several sources"]


def _jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_queries(ids=None, limit=None):
    rows = _jsonl(config.QUERIES)
    if ids is not None:   # an empty list is none, not all: each can cost money. So is a limit of 0
        rows = [r for r in rows if r["id"] in ids]
    return rows if limit is None else rows[:max(0, limit)]


def generate_queries(n, chat_json=llm.chat_json):
    """Add n generated questions to queries.jsonl, spread over the use cases."""
    existing = load_queries()
    share = {u: n // len(USE_CASES) + (i < n % len(USE_CASES)) for i, u in enumerate(USE_CASES)}
    user = "\n".join(f"- {u}: {k}" for u, k in share.items() if k)
    if existing:
        user += "\n\nAlready in the set; write different ones:\n" + \
            "\n".join(f"- {q['question']}" for q in existing)
    made = chat_json(prompts.QUERIES, user, model=config.JUDGE_MODEL, temperature=0.8).get("queries")
    made = [q for q in (made if isinstance(made, list) else [])
            if isinstance(q, dict) and str(q.get("question", "")).strip()][:n]
    start = len(existing)
    with config.QUERIES.open("a", encoding="utf-8") as f:
        for i, q in enumerate(made, 1):
            f.write(json.dumps({"id": f"q{start + i:02d}", "use_case": str(q.get("use_case", "")),
                                "question": str(q["question"]).strip()}, ensure_ascii=False) + "\n")
    return len(made)


def run_queries(queries, redo=False, log=print, budget=None):
    """Produce runs/<id>/report.md for each question that does not have one.
    `budget` caps what the whole batch may spend: each run's own cap is cut to what is left
    of it, and no run starts with less than half a run's cap left, since a run on scraps
    produces a report from almost nothing that later looks like any other. The report itself
    is written even at the cap, so a batch can pass its budget by the cost of one report.

    A run is made in a folder beside the old one and takes its place only when it has produced
    a report, so a rerun that fails (no key, the service down) leaves the earlier run alone."""
    failed, spent = [], 0.0
    for q in queries:
        folder = config.RUNS / q["id"]
        if (folder / "report.md").exists() and not redo:
            log(f"{q['id']}: report exists, skipped")
            continue
        left = None if budget is None else budget - spent
        if left is not None and left < config.MAX_USD / 2:
            log(f"stopped at the batch cap of ${budget:.2f} (spent ${spent:.2f}); {q['id']} and later not run")
            break
        log(f"{q['id']}: {q['question']}")
        llm.usage.reset(limit=config.MAX_USD if left is None else min(config.MAX_USD, left))
        making = folder.with_name(folder.name + ".new")
        try:
            # fresh: an earlier attempt's sources and steps must not leak into this one
            agent = Agent(q["question"], Workspace(making, fresh=True), log=log)
            agent.run()
        except Exception as e:  # for example the plan could not be made
            failed.append(q["id"])
            spent += llm.usage.cost
            shutil.rmtree(making, ignore_errors=True)
            log(f"  failed: {e.__class__.__name__}: {str(e)[:200]}")
            continue
        spent += llm.usage.cost
        if folder.exists():
            shutil.rmtree(folder)
        making.rename(folder)
        info = {"question": q["question"], "stopped": agent.stopped, "write_error": agent.write_error,
                "report_cut": agent.report_cut, "report_check": agent.checked, "digests_cut": agent.digests_cut,
                "notes_refused": agent.notes_refused, "steps": len(agent.memory.steps), "agent_model": config.AGENT_MODEL,
                "web": WEB["how"], **llm.usage.as_dict()}
        write_text(folder / "run.json", json.dumps(info, indent=1))
        log(f"  {agent.stopped}; {info['steps']} steps, ${info['cost_usd']}  (batch so far ${spent:.2f})")
    return failed


def parts_for(question):
    """What a complete answer to this question must cover; made once and kept in results/parts.json."""
    path = config.RESULTS / "parts.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not saved.get(question):
        saved[question] = judge.question_parts(question)
        config.RESULTS.mkdir(exist_ok=True)
        write_text(path, json.dumps(saved, ensure_ascii=False, indent=1))
    return saved[question]


def systems_for(query_id):
    """{name: (report text, workspace or None)} for the agent and any reference reports."""
    out = {}
    report = config.RUNS / query_id / "report.md"
    if report.exists():
        out["agent"] = (report.read_text(encoding="utf-8"), Workspace(config.RUNS / query_id))
    for f in sorted((config.REFERENCES / query_id).glob("*.md")):
        if f.stem.lower() != "agent":  # that name is the agent's own row
            out[f.stem] = (f.read_text(encoding="utf-8", errors="replace"), None)
    return out


def judge_queries(queries, support_k=8, only=None, log=print):
    """Score every report for the given questions, replacing their rows in results/scores.jsonl.
    `only` limits it to some systems (for example ["agent"] after rerunning the agent);
    the other systems' existing rows are kept."""
    config.RESULTS.mkdir(exist_ok=True)
    path = config.RESULTS / "scores.jsonl"
    rows = _jsonl(path)   # a row is replaced when its new score exists, not before

    def save():
        write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    llm.usage.reset(limit=config.JUDGE_MAX_USD)
    try:
        for q in queries:
            if q.get("expect"):
                continue   # scored by check_failures
            systems = systems_for(q["id"])
            for name, (report, ws) in systems.items():
                if only is not None and name not in only:
                    continue
                try:
                    row = {"id": q["id"], "system": name,
                           "stats": judge.stats(report, ws.sources if ws else None),
                           "rubric": judge.rubric(q["question"], report, parts_for(q["question"]))}
                    if ws:  # only the agent's run has the source pages on disk
                        found = grounding(judge.body_of(report), ws)
                        row["grounding"] = {k: found[k] for k in ("particulars", "found", "share")}
                        row["support"] = judge.support(report, ws, k=support_k)
                        row["coverage_vs"] = {other: judge.coverage_against(q["question"], report, ref)
                                              for other, (ref, _) in systems.items() if other != name}
                except llm.BudgetExceeded:
                    raise
                except Exception as e:
                    log(f"{q['id']} {name}: not scored ({e.__class__.__name__}: {str(e)[:150]})")
                    continue
                rows[:] = [r for r in rows if (r["id"], r["system"]) != (row["id"], row["system"])] + [row]
                save()
                log(f"{q['id']} {name}: " + " ".join(
                    f"{c}={row['rubric'][c]['score']}" for c in judge.CRITERIA))
    except llm.BudgetExceeded:
        log(f"stopped at the judging cap of ${config.JUDGE_MAX_USD:.2f}; scores so far are saved")
    save()
    table = summary(rows)
    write_text(config.RESULTS / "summary.md", table)
    log(f"judging cost ${llm.usage.cost:.4f}")
    return table


def _mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def _cell(value):
    return "-" if value is None else str(value)


def _support_cell(rows):
    """Supported share over every statement checked, with the count it rests on."""
    checked = sum((r.get("support") or {}).get("checked") or 0 for r in rows)
    points = sum((r.get("support") or {}).get("points") or 0 for r in rows)
    return f"{points / checked:.2f} of {checked}" if checked else None


def summary(rows):
    names = sorted({r["system"] for r in rows}, key=lambda n: (n != "agent", n))
    head = ["system", "reports"] + judge.CRITERIA + ["statements supported", "figures and dates found in sources",
                                                     "citations to unread sources", "cut off", "words"]

    def line(label, mine):
        cells = [label, len(mine)] + [_mean(r["rubric"][c]["score"] for r in mine) for c in judge.CRITERIA]
        unknown = [len(r["stats"]["unknown_citations"]) for r in mine
                   if r["stats"].get("unknown_citations") is not None]
        found = [r["grounding"] for r in mine if r.get("grounding") and r["grounding"]["particulars"]]
        share = (f"{sum(g['found'] for g in found) / sum(g['particulars'] for g in found):.2f}" if found else None)
        known = [r for r in mine if "ends_mid_sentence" in r["stats"]]
        cut = sum(1 for r in known if r["stats"]["ends_mid_sentence"] or r["stats"].get("marked_incomplete")) if known else None
        cells += [_support_cell(mine), share, sum(unknown) if unknown else None, cut,
                  _mean(r["stats"]["words"] for r in mine)]
        return "| " + " | ".join(_cell(c) for c in cells) + " |"

    top = "| " + " | ".join(head) + " |\n|" + "---|" * len(head)
    text = "All reports\n\n" + top + "\n" + "\n".join(
        line(n, [r for r in rows if r["system"] == n]) for n in names) + "\n"
    # A reference system usually has reports for only some questions, so the
    # fair comparison is on the questions both have.
    agent = {r["id"]: r for r in rows if r["system"] == "agent"}
    for name in names:
        theirs = {r["id"]: r for r in rows if r["system"] == name}
        both = sorted(set(agent) & set(theirs))
        if name == "agent" or not both:
            continue
        text += (f"\nThe {len(both)} question{'s' if len(both) != 1 else ''} with a {name} report\n\n{top}\n"
                 + line("agent", [agent[i] for i in both]) + "\n" + line(name, [theirs[i] for i in both]) + "\n")
        share = _mean((agent[i].get("coverage_vs") or {}).get(name, {}).get("covered") for i in both)
        text += f"\nShare of {name}'s key points that the agent's reports also make: {_cell(share)}\n"
    return text


# -- questions that test a kind of failure -------------------------------------------
def meets(expect, body):
    """Which of the things a right answer must say are missing: each is a list of patterns, any of
    which will do. Figures and names, not wording, as far as the question allows. A citation is not
    part of what the report says: [5] must not pass for five."""
    text = re.sub(r"\\[,;:! ]", " ", re.sub(CITATION, "", body).replace("{,}", ","))   # spaces and commas of LaTeX
    text = re.sub(r"[*_`$]", "", text)
    return [group[0] for group in expect if not any(re.search(p, text, re.I) for p in group)]


def check_failures(queries):
    """Score the questions that have "expect", by program: a report is right when it says
    everything expected. Also counted: citations to sources it never read. Saved results are
    replaced question by question: the runs are not in the repository, and a copy without them
    shows what was saved."""
    path, new = config.RESULTS / "failures.jsonl", {}
    for q in queries:
        folder = config.RUNS / q["id"]
        if not q.get("expect") or not all((folder / f).exists() for f in ("report.md", "run.json")):
            continue   # run.json is written last: without it the run did not end
        report = (folder / "report.md").read_text(encoding="utf-8")
        info = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        missing = meets(q["expect"], judge.body_of(report))
        new[q["id"]] = ({"id": q["id"], "kind": q["use_case"].split(": ", 1)[-1], "question": q["question"], "right": not missing,
                     "missing": missing, "unknown_citations": judge.stats(report, Workspace(folder).sources)["unknown_citations"],
                     **{k: info.get(k) for k in ("stopped", "steps", "cost_usd", "agent_model", "web")}})
    saved = {r["id"]: r for r in _jsonl(path)}
    rows = [r for _, r in sorted({**saved, **new}.items())]
    if not rows:
        return "No failure question has been run yet: python -m deep_research run --ids f01 f02 ..."
    if new:
        config.RESULTS.mkdir(exist_ok=True)
        write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    lines = ["| What it tests | Questions | Right | Wrong |", "|---|---|---|---|"]
    for kind in dict.fromkeys(r["kind"] for r in rows):
        mine = [r for r in rows if r["kind"] == kind]
        lines.append(f"| {kind} | {len(mine)} | {sum(r['right'] for r in mine)} | {', '.join(r['id'] for r in mine if not r['right']) or '-'} |")
    lines.append(f"| All | {len(rows)} | {sum(r['right'] for r in rows)} | |")
    cost = sum(r["cost_usd"] or 0 for r in rows)
    return "\n".join(lines) + f"\n\nCitations to sources never read: {sum(len(r['unknown_citations'] or []) for r in rows)}. Cost of the runs: ${cost:.2f}."


# -- is it only one judge's opinion? ------------------------------------------------------
def _ranks(values):
    order = sorted(values)
    return [order.index(v) + (order.count(v) - 1) / 2 for v in values]


def rank_correlation(a, b):
    """Spearman's: 1 when two judges put the reports in the same order, 0 when their orders have
    nothing to do with each other. None when a judge gives every report the same score."""
    a, b = _ranks(a), _ranks(b)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va, vb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (va * vb) ** 0.5 if va and vb else None


def spread(pairs, times=2000):
    """What the rank correlation could have been with other reports of the same kind: the middle 95%
    of its values over samples drawn from these, with repeats. The same every time it is run."""
    rng, got = random.Random(0), []
    for _ in range(times):
        r = rank_correlation(*zip(*rng.choices(pairs, k=len(pairs))))
        if r is not None:
            got.append(r)
    got.sort()
    return (got[int(0.025 * len(got))], got[int(0.975 * len(got))]) if got else None


def other_judges(queries, models, max_usd, log=print):
    """Have other models answer the judge's questions about the reports it has scored, with the
    same list of what each answer must cover. Nothing is scored twice by the same model."""
    path = config.RESULTS / "judges.jsonl"
    rows = _jsonl(path)
    asked = {q["id"]: q["question"] for q in queries}
    llm.usage.reset(limit=max_usd)
    try:
        for s in _jsonl(config.RESULTS / "scores.jsonl"):
            if s["id"] not in asked:
                continue
            report = (systems_for(s["id"]).get(s["system"]) or [None])[0]
            if report is None:   # the runs are not in the repository
                log(f"{s['id']} {s['system']}: its report is not on this computer, skipped")
                continue
            for model in models:
                if any((r["id"], r["system"], r["judge"]) == (s["id"], s["system"], model) for r in rows):
                    continue
                try:
                    got = judge.rubric(asked[s["id"]], report, parts_for(asked[s["id"]]), model=model)
                except llm.BudgetExceeded:
                    raise
                except Exception as e:
                    log(f"{s['id']} {s['system']} {model}: not scored ({e.__class__.__name__}: {str(e)[:120]})")
                    continue
                rows.append({"id": s["id"], "system": s["system"], "judge": model,
                             "scores": {c: got[c]["score"] for c in judge.CRITERIA}})
                write_text(path, "".join(json.dumps(r) + "\n" for r in rows))
    except llm.BudgetExceeded:
        log(f"stopped at the cap of ${max_usd:.2f}; scores so far are saved")
    log(f"cost ${llm.usage.cost:.4f}")
    return compare_judges()


def compare_judges():
    """Tables of the saved scores, report by report: each other judge against the main one, then the
    other judges against each other."""
    main = {(r["id"], r["system"]): {c: r["rubric"][c]["score"] for c in judge.CRITERIA} for r in _jsonl(config.RESULTS / "scores.jsonl")}
    rows, out = _jsonl(config.RESULTS / "judges.jsonl"), []
    others = {m: {(r["id"], r["system"]): r["scores"] for r in rows if r["judge"] == m} for m in dict.fromkeys(r["judge"] for r in rows)}
    compared = [(m, theirs, config.JUDGE_MODEL, main, "main judge", "this one") for m, theirs in others.items()]
    compared += [(m, others[m], n, others[n], n.split("/")[-1], m.split("/")[-1])
                 for i, n in enumerate(others) for m in list(others)[i + 1:]]
    for model, theirs, against, first, one, two in compared:
        both = sorted(set(first) & set(theirs))
        out += [f"{model} against {against}, {len(both)} reports", "",
                f"| criterion | mean, {one} | mean, {two} | within 0.5 | within 1 | same order (rank correlation) | 95% range |", "|---|---|---|---|---|---|---|"]
        for c in judge.CRITERIA:
            pairs = [(first[k][c], theirs[k][c]) for k in both if first[k][c] is not None and theirs[k][c] is not None]
            if not pairs:
                continue
            a, b = zip(*pairs)
            r, could = rank_correlation(a, b), spread(pairs)
            near = lambda d: sum(abs(x - y) <= d + 1e-9 for x, y in pairs) / len(pairs)
            out.append(f"| {c} | {sum(a) / len(a):.2f} | {sum(b) / len(b):.2f} | {near(0.5):.0%} | {near(1):.0%} | "
                       f"{'-' if r is None else f'{r:.2f}'} | {'-' if could is None else f'{could[0]:.2f} to {could[1]:.2f}'} |")
        out.append("")
    return "\n".join(out) or "No other judge has scored anything yet."
