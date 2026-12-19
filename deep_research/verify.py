"""Are the figures and dates of a report on the pages it cites? Counted by program, no model."""
import re

from .memory import cited_ids


def _is_rule(line):
    return bool(re.fullmatch(r"\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?", line.strip()))


# The specific figures and the dates in a cited line are looked for in the whole text of the
# pages the line cites. It costs nothing and reads every cited line of every report.
#
# What it can and cannot say. A figure that is found may be on the page in another connection,
# so "found" is weak evidence: in a control where each line is checked against pages from a
# different question, a share of figures is still "found" by chance (results/earlier/writing_check.md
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
