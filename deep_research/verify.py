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
        ids = [n for n in cited_ids(line) if n in readable][:6]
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
# The specific figures and the dates in a cited line are looked for in the whole text of the
# pages the line cites. It costs nothing and reads every cited line of every report.
#
# What it can and cannot say. A figure that is found may be on the page in another connection,
# so "found" is weak evidence: in a control where each line is checked against pages from a
# different question, a share of figures is still "found" by chance (results/writing_check.md
# gives the numbers). A figure that is NOT found on any cited page is strong evidence that the
# report says something its source does not. Names are not counted: matched as bare words they
# are found almost anywhere, and most capitalised words in a report are not names at all.

MONTHS = "january february march april may june july august september october november december".split()
_MONTH = r"(" + "|".join(m[:3] + r"[a-z]*\.?" for m in MONTHS) + r")"
_DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
_YEAR = r"((?:19|20)\d\d)"
DATE = re.compile(rf"\b(?:{_MONTH}\s+(?:{_DAY},?\s+)?{_YEAR}|{_DAY}\s+{_MONTH},?\s+{_YEAR})\b", re.I)
NUMBER = re.compile(r"(?<![\w.])\$?\d[\d,]*(?:\.\d+)?%?")


def _date_parts(text):
    """(month number, day or None, year) of a date as DATE matches it."""
    m = DATE.match(text)
    month, day, year = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(5), m.group(4), m.group(6))
    number = next(i for i, name in enumerate(MONTHS, 1) if name.startswith(month[:3].lower()))
    return number, (int(day) if day else None), year


def particulars(line):
    """The dates and the specific figures a line states: (kind, text) pairs. A figure counts as
    specific if it has three or more digits, a decimal point, or a $ or % sign: "12" could be
    anything, "$12", "12.5" and "1,200" could not."""
    text = re.sub(r"\[\d+(?:\s*[,-]\s*\d+)*\]", " ", line)
    text = re.sub(r"\*\*|__", "", text)
    found, taken = [], []
    for m in DATE.finditer(text):
        found.append(("date", m.group(0)))
        taken.append(m.span())
    for m in NUMBER.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        raw = m.group(0).rstrip(".")
        core = raw.strip("$%").replace(",", "").rstrip(".")
        if sum(c.isdigit() for c in core) >= 3 or "." in core or raw != raw.strip("$%"):
            found.append(("number", core))
    return list(dict.fromkeys(found))


def in_text(kind, value, page):
    """Is this particular in the page? `page` is lower-cased with thousands commas removed."""
    if kind == "date":
        month, day, year = _date_parts(value)
        name = MONTHS[month - 1][:3] + r"[a-z]*\.?"
        if day is None:
            return bool(re.search(rf"\b{name},?\s+(?:\d{{1,2}}(?:st|nd|rd|th)?,?\s+)?{year}\b", page)
                        or re.search(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{name},?\s+{year}\b", page)
                        or re.search(rf"\b{year}-{month:02d}\b", page))
        return bool(re.search(rf"\b{name}\s+{day}(?:st|nd|rd|th)?,?\s+{year}\b", page)
                    or re.search(rf"\b{day}(?:st|nd|rd|th)?\s+{name},?\s+{year}\b", page)
                    or re.search(rf"\b{year}-{month:02d}-{day:02d}\b", page))
    return bool(re.search(rf"(?<![\w.]){re.escape(value)}(?!\d|\.\d)", page))


def grounding(body, workspace, pages_from=None):
    """Of the dates and specific figures in cited lines, the share found in the cited pages.
    `pages_from` checks against another run's pages instead, as a control: it shows how many
    are "found" by chance."""
    source = pages_from or workspace
    readable = {s["id"] for s in source.sources}
    pages, total, missing = {}, 0, []
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or _is_rule(line) or not cited_ids(line):
            continue
        for i in (n for n in cited_ids(line) if n in readable and n not in pages):
            pages[i] = re.sub(r"(?<=\d),(?=\d{3})", "", source.text(i).lower())
        texts = [pages[i] for i in cited_ids(line) if i in readable]
        for kind, value in particulars(line):
            total += 1
            if not any(in_text(kind, value, t) for t in texts):
                missing.append({"kind": kind, "value": value, "line": line.strip()[:200]})
    return {"particulars": total, "found": total - len(missing),
            "share": round((total - len(missing)) / total, 2) if total else None, "missing": missing}
