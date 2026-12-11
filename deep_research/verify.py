"""Check a draft report against its sources before it is kept.

The writing model tends to add a particular (a date, a figure, a name, a reason)
that the cited page does not give. So each line of the draft that carries a
citation is put beside the text of the sources it cites, and a model either
passes it or rewrites it to say only what that text says. The program decides
whether a rewrite is accepted: it may not cite a source the line did not cite,
change the shape of a table row, or grow.
"""
import re

from . import config, llm, prompts
from .judge import _passages
from .memory import cited_ids

LEAD = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+|\s*>\s*)")


def _cells(line):
    return line.strip().count("|") if line.strip().startswith("|") else 0


def _is_rule(line):
    return bool(re.fullmatch(r"\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?", line.strip()))


def cited_lines(body, readable):
    """(line index, [source ids it cites that the run read]) for each line worth checking."""
    out = []
    for i, line in enumerate(body.splitlines()):
        if not line.strip() or line.lstrip().startswith("#") or _is_rule(line):
            continue
        ids = [n for n in cited_ids(line) if n in readable][:3]
        if ids:
            out.append((i, ids))
    return out


def _source_text(workspace, source_id, lines, budget):
    text = workspace.text(source_id)
    if len(text) <= budget:
        return text
    size = 2000
    return "\n---\n".join(_passages(text, " ".join(lines), size=size, top=max(1, budget // size)))


def acceptable(old, new):
    """May this rewrite replace the line? Returns the line to keep, or None."""
    new = " ".join(str(new).split()) if not _cells(old) else str(new).strip()
    if not new:
        return None if _cells(old) else ""  # a table row is never dropped: the table would break
    if _cells(old) != _cells(new):
        return None
    if not cited_ids(new) or not set(cited_ids(new)) <= set(cited_ids(old)):
        return None
    if len(new) > len(old) * 1.25 + 20:
        return None
    lead = LEAD.match(old)
    if lead and not LEAD.match(new):
        new = lead.group(1) + new.lstrip()
    elif not lead and not _cells(old):
        new = old[: len(old) - len(old.lstrip())] + new.lstrip()
    return new


def check_report(body, workspace, chat_json=llm.chat_json, log=lambda _: None):
    """The body with unsupported particulars taken out, and a record of each change."""
    lines = body.splitlines()
    readable = {s["id"] for s in workspace.sources}
    groups = {}
    for i, ids in cited_lines(body, readable):
        groups.setdefault(tuple(ids), []).append(i)
    changes, failed = [], 0
    for ids, where in groups.items():
        for start in range(0, len(where), config.CHECK_LINES):
            batch = where[start: start + config.CHECK_LINES]
            texts = [lines[i] for i in batch]
            sources = "\n\n".join(
                f"=== Source [{s}] ===\n{_source_text(workspace, s, texts, config.CHECK_CHARS // len(ids))}"
                for s in ids)
            user = (f"{sources}\n\n=== Lines of the draft that cite "
                    f"{'this source' if len(ids) == 1 else 'these sources'} ===\n" +
                    "\n".join(f"{n}. {t.strip()}" for n, t in enumerate(texts, 1)))
            try:
                got = chat_json(prompts.CHECK, user, model=config.SUMMARY_MODEL, temperature=0).get("lines")
            except Exception:  # the check could not be made: the draft lines stand
                failed += len(batch)
                continue
            for item in got if isinstance(got, list) else []:
                if not isinstance(item, dict) or item.get("ok") is not False or "rewrite" not in item:
                    continue
                try:
                    n = int(float(str(item.get("n")).strip()))
                except (ValueError, OverflowError):
                    continue
                if not 1 <= n <= len(batch):
                    continue
                i = batch[n - 1]
                new = acceptable(lines[i], item.get("rewrite") or "")
                if new is None or new == lines[i]:
                    continue
                changes.append({"line": i + 1, "before": lines[i], "after": new,
                                "removed": str(item.get("removed", ""))[:300]})
                lines[i] = new
    dropped = {c["line"] - 1 for c in changes if c["after"] == ""}
    kept = [line for i, line in enumerate(lines) if i not in dropped]
    log(f"  checked {sum(len(w) for w in groups.values())} cited lines against their sources: "
        f"{len(changes) - len(dropped)} rewritten, {len(dropped)} removed"
        + (f", {failed} not checked" if failed else ""))
    return "\n".join(kept), {"cited_lines": sum(len(w) for w in groups.values()),
                             "rewritten": len(changes) - len(dropped), "removed": len(dropped),
                             "not_checked": failed, "changes": changes}


# -- a count that needs no model -------------------------------------------
# Figures, dates and names in a cited line are looked for in the whole text of the pages the
# line cites. It cannot tell whether a reason or a relation is in the source, and a name can
# be on the page in another connection, so it understates what is unsupported. But it reads
# every cited line of every report, the whole page, and costs nothing.

MONTHS = "january february march april may june july august september october november december".split()
DATE = re.compile(r"\b(" + "|".join(m[:3] + r"[a-z]*\.?" for m in MONTHS) + r")\s+(?:(\d{1,2})(?:st|nd|rd|th)?,?\s+)?((?:19|20)\d\d)\b", re.I)
NUMBER = re.compile(r"(?<![\w.])\$?\d[\d,]*(?:\.\d+)?")
NAME = re.compile(r"`[^`]+`|\b[A-Za-z]*[A-Z][A-Za-z]*\d[\w.-]*|\b[A-Z][a-z]*[A-Z][\w-]*|\b[A-Z]{2,}[\w-]*|(?<=[a-z,;:(] )[A-Z][a-z]{2,}(?: [A-Z][a-z]+)*")


def particulars(line):
    """The figures, dates and names a line states: (kind, text) pairs."""
    text = re.sub(r"\[\d+(?:\s*[,-]\s*\d+)*\]", " ", line)
    text = re.sub(r"\*\*|__", "", text)
    found, taken = [], []
    for m in DATE.finditer(text):
        found.append(("date", m.group(0)))
        taken.append(m.span())
    free = lambda m: not any(a <= m.start() < b for a, b in taken)
    for m in NUMBER.finditer(text):
        core = m.group(0).lstrip("$").replace(",", "").rstrip(".")
        if free(m) and (len(core) > 1 or m.group(0).startswith("$")):  # a lone digit says little
            found.append(("number", core))
    for m in NAME.finditer(text):
        if free(m) and len(m.group(0).strip("`")) > 2:
            found.append(("name", m.group(0).strip("`")))
    return list(dict.fromkeys(found))


def in_text(kind, value, page):
    """Is this particular in the page? `page` is lower-cased with thousands commas removed."""
    if kind == "date":
        month, day, year = DATE.match(value).groups()
        pattern = month[:3].lower() + r"[a-z]*\.?\s+" + (rf"{int(day)}(?:st|nd|rd|th)?,?\s+" if day else r"(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?") + year
        return bool(re.search(pattern, page) or (day and re.search(rf"{year}-\d\d-{int(day):02d}", page)))
    if kind == "number":
        return bool(re.search(rf"(?<![\d.]){re.escape(value)}(?!\d|\.\d)", page))
    return value.lower() in page


def grounding(body, workspace):
    """Of the figures, dates and names in cited lines, the share found in the cited pages."""
    readable = {s["id"] for s in workspace.sources}
    pages, total, missing = {}, 0, []
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or _is_rule(line) or not cited_ids(line):
            continue
        for i in (n for n in cited_ids(line) if n in readable and n not in pages):
            pages[i] = re.sub(r"(?<=\d),(?=\d{3})", "", workspace.text(i).lower())
        texts = [pages[i] for i in cited_ids(line) if i in readable]
        for kind, value in particulars(line):
            total += 1
            if not any(in_text(kind, value, t) for t in texts):
                missing.append({"kind": kind, "value": value, "line": line.strip()[:200]})
    return {"particulars": total, "found": total - len(missing),
            "share": round((total - len(missing)) / total, 2) if total else None, "missing": missing}
