"""Run the agent over a set of questions, score the reports, and compare.

Files, all under the project folder:
  queries.jsonl                 one {"id", "use_case", "question"} per line
  runs/<id>/report.md           the agent's report for that question
  references/<id>/<name>.md     a report on the same question from another
                                system (for example Gemini or ChatGPT deep
                                research), pasted in by hand
  human_scores.csv              your own 1-5 scores, to check the judge against
  results/scores.jsonl          one line per (question, system)
  results/summary.md            the tables

One question failing does not stop the others, and each score is saved as soon
as it exists."""
import csv
import json
import shutil

from . import config, judge, llm, prompts
from .agent import Agent
from .tools import Workspace, write_text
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
    if ids:
        rows = [r for r in rows if r["id"] in ids]
    return rows[:limit] if limit else rows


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
                "report_check": agent.checked,
                "report_cut": agent.report_cut, "digests_cut": agent.digests_cut,
                "notes_refused": agent.notes_refused, "steps": len(agent.memory.steps), "agent_model": config.AGENT_MODEL, **llm.usage.as_dict()}
        write_text(folder / "run.json", json.dumps(info, indent=1))
        log(f"  {agent.stopped}; {info['steps']} steps, ${info['cost_usd']}  (batch so far ${spent:.2f})")
    return failed


def revise_runs(queries, log=print):
    """Apply the check of a report against its sources to runs already saved, without
    researching again. The result is written beside the report as report_checked.md, with the
    changes in revisions.json; report.md is left as it was."""
    from .agent import source_list
    from .judge import body_of
    from .tools import Workspace
    from .verify import check_report
    spent = 0.0
    for q in queries:
        folder = config.RUNS / q["id"]
        draft = folder / "report.md"
        if not draft.exists():
            continue
        ws = Workspace(folder)
        log(f"[{q['id']}]")
        spent += llm.usage.cost
        llm.usage.reset(limit=config.MAX_USD)  # the same cap as a run, for each report
        body, record = check_report(body_of(draft.read_text(encoding="utf-8")).rstrip(), ws, log=log)
        write_text(folder / "report_checked.md", body + source_list(body, ws.sources))
        write_text(folder / "revisions.json", json.dumps(record, ensure_ascii=False, indent=1))
    return {"cost_usd": round(spent + llm.usage.cost, 4)}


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
            systems = systems_for(q["id"])
            for name, (report, ws) in systems.items():
                if only and name not in only:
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


def agreement():
    """How closely the judge's scores match the human scores in human_scores.csv."""
    scores = _jsonl(config.RESULTS / "scores.jsonl")
    if not scores:
        return "No judge scores yet. Run `judge` first."
    if not config.HUMAN_SCORES.exists():
        return f"No human scores: {config.HUMAN_SCORES} does not exist."
    judged = {(r["id"].strip().lower(), r["system"].strip().lower()): r["rubric"] for r in scores}
    pairs = {c: [] for c in judge.CRITERIA}
    unmatched, unreadable = [], 0
    with config.HUMAN_SCORES.open(encoding="utf-8-sig", newline="") as f:  # -sig: Excel adds a marker
        for row in csv.DictReader(f):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            key = (row.get("id", "").lower(), row.get("system", "").lower())
            if not any(key):
                continue
            rub = judged.get(key)
            if rub is None:
                unmatched.append(f"{key[0]}/{key[1]}")
                continue
            for c in judge.CRITERIA:
                if not row.get(c) or rub[c]["score"] is None:
                    continue
                try:
                    pairs[c].append((float(row[c]), rub[c]["score"]))
                except ValueError:
                    unreadable += 1
    lines = ["| criterion | reports | exact | within 1 | mean human | mean judge |", "|---|---|---|---|---|---|"]
    for c, p in pairs.items():
        if not p:
            lines.append(f"| {c} | 0 | - | - | - | - |")
            continue
        n = len(p)
        lines.append(f"| {c} | {n} | {sum(abs(h - j) < 0.5 for h, j in p) / n:.0%} | "
                     f"{sum(abs(h - j) <= 1 for h, j in p) / n:.0%} | "
                     f"{sum(h for h, _ in p) / n:.2f} | {sum(j for _, j in p) / n:.2f} |")
    if unmatched:
        lines.append(f"\nRows with no judge score for that id and system: {', '.join(unmatched)}")
    if unreadable:
        lines.append(f"\n{unreadable} score{'s' if unreadable != 1 else ''} could not be read as a number.")
    return "\n".join(lines)
