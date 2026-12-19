"""Does the judge notice a worse report?

A judge that gives every report top marks measures nothing. This takes a
report, damages it by program in four known ways, and scores each damaged copy
next to the original. Each kind of damage should lower one particular score;
if it does not, that score cannot be trusted to tell reports apart.

The damage is made by program, not by a model, so it is free, the same every
time, and works on a report about anything."""
import random
import re

from . import judge
from .memory import CITATION


def _split(report):
    """(body, sources section or '')."""
    body = judge.body_of(report)
    return body, report[len(body):]


def _blocks(body):
    return [b.strip("\n") for b in re.split(r"\n\s*\n", body) if b.strip()]


def no_citations(report):
    """Every citation mark removed, and the source list with them."""
    body, _ = _split(report)
    return re.sub(r"[ \t]*" + CITATION, "", body)


def second_half_removed(report):
    """The later half of the body deleted; whatever it covered is now missing."""
    body, sources = _split(report)
    blocks = _blocks(body)
    return "\n\n".join(blocks[: max(1, len(blocks) // 2)]) + "\n" + sources


def scrambled(report, seed=0):
    """The same paragraphs, headings and tables in a random order."""
    body, sources = _split(report)
    blocks = _blocks(body)
    order = list(range(len(blocks)))
    while len(blocks) > 2 and order == sorted(order):
        random.Random(seed).shuffle(order)
        seed += 1
    return "\n\n".join(blocks[i] for i in order) + "\n" + sources


def numbers_changed(report):
    """Every figure and year altered, citations left as they were. The text
    still reads well, but it no longer says what its sources say."""
    body, sources = _split(report)
    marks = []

    def hold(m):  # keep citation marks out of the way of the number changes
        marks.append(m.group(0))
        return f"\x00{len(marks) - 1}\x00"

    def change(m):
        text = m.group(0)
        if re.fullmatch(r"(19|20)\d\d", text):
            return str(int(text) + 3)
        if "." in text:
            whole, frac = text.split(".")
            return f"{int(whole.replace(',', '')) * 3 + 1}.{frac}"
        return str(int(text.replace(",", "")) * 3 + 1)

    held = re.sub(CITATION, hold, body)
    changed = re.sub(r"(?<![\w\x00])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w\x00])", change, held)
    return re.sub(r"\x00(\d+)\x00", lambda m: marks[int(m.group(1))], changed) + sources


# damage name -> (function, the score it should lower)
DAMAGES = {
    "citations removed": (no_citations, "citations"),
    "second half removed": (second_half_removed, "coverage"),
    "order scrambled": (scrambled, "structure"),
    "numbers changed": (numbers_changed, "statements supported"),
}


def check(question, report, workspace, support_k=8, log=print, rows=None):
    """Score the report and each damaged copy. Returns rows of
    {damage, target, original, damaged, noticed} and the original's scores. A list given as `rows`
    is filled row by row, so what was paid for is kept when the cap stops this half way."""
    parts = judge.question_parts(question)  # once, so every copy is held to the same list
    base = judge.rubric(question, report, parts)
    base_support = judge.support(report, workspace, k=support_k)
    log("original: " + " ".join(f"{c}={base[c]['score']}" for c in judge.CRITERIA) +
        f" supported={base_support['supported']}")
    rows = [] if rows is None else rows
    for name, (damage, target) in DAMAGES.items():
        damaged = damage(report)
        if target == "statements supported":
            # Judge the statements the damage changed, before and after. A random sample holds
            # mostly statements with no number in them, which the damage leaves alone.
            old, new = judge.cited_statements(report), judge.cited_statements(damaged)
            changed = [i for i, (a, b) in enumerate(zip(old, new)) if a[0] != b[0]] if len(old) == len(new) else []
            if changed:
                picked = random.Random(0).sample(changed, min(support_k, len(changed)))
                before = judge.support(report, workspace, k=support_k, indices=picked)["supported"]
                after = judge.support(damaged, workspace, k=support_k, indices=picked)["supported"]
            else:
                before = after = None
            others = {"statements_changed": len(changed)}
        else:
            scores = judge.rubric(question, damaged, parts)
            before, after = base[target]["score"], scores[target]["score"]
            others = {c: scores[c]["score"] for c in judge.CRITERIA}
        # A drop of one answer in one check is noise. It has to be a real one.
        margin = 0.25 if target == "statements supported" else 0.5
        noticed = None if before is None or after is None else before - after >= margin
        rows.append({"damage": name, "target": target, "original": before, "damaged": after,
                     "noticed": noticed, "all_scores": others})
        log(f"{name}: {target} {before} -> {after} "
            f"({'could not be compared' if noticed is None else 'noticed' if noticed else 'NOT noticed'})")
    return rows, base, base_support


def table(rows):
    lines = ["| damage | score it should lower | original | damaged | noticed |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['damage']} | {r['target']} | {r['original']} | {r['damaged']} | "
                     f"{'not compared' if r['noticed'] is None else 'yes' if r['noticed'] else 'NO'} |")
    return "\n".join(lines)


def summary(by_run):
    """One line for each kind of damage over several reports: {run: rows from check()}."""
    lines = ["| damage | score it should lower | reports | noticed | mean fall | not noticed in |", "|---|---|---|---|---|---|"]
    for name, (_, target) in DAMAGES.items():
        rows = {run: r for run, got in by_run.items() for r in got if r["damage"] == name}
        told = {run: r for run, r in rows.items() if r["noticed"] is not None}
        fall = [r["original"] - r["damaged"] for r in told.values()]
        mean = f"{sum(fall) / len(fall):.2f}" if fall else "-"
        missed = ", ".join(run for run, r in told.items() if not r["noticed"]) or "-"
        lines.append(f"| {name} | {target} | {len(told)} | {sum(r['noticed'] for r in told.values())} | {mean} | {missed} |")
    return "\n".join(lines)
