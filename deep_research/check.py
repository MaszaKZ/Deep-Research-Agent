"""Check a draft report against its sources before it is kept.

The writer works from notes and digests, so it can get wrong what a page it cites says
correctly. Here each cited line of the draft is put beside the pages themselves:

1. First look. A model is shown the line and the parts of its cited pages nearest to it, and
   names the words the pages do not bear out.
2. Second look. A part of a page can mislead: a table says one thing and the text beside it which
   year the table is for. So the doubts are settled with the whole of the cited pages, or most of a
   very long one, and with the nearest parts of other pages the run read: stated after all, stated
   by a source the line does not cite, contradicted, or absent.
3. The model writes the line again, and the program decides what of it is kept. A change in a
   sentence that no settled doubt is about is undone. A contradiction needs the source's own words.
   A figure or date may come in only from such a quotation, and go only if it was itself doubted.
4. Third look. The corrected line is checked as the first one was, with the pages of the second
   look. If it says something new that they do not bear out, the line goes back to what it was.
5. Lines without a citation, such as the opening summary, are brought in line with the corrections.

A check that cannot be made leaves the line as it was, and is counted."""
import difflib
import re
from concurrent.futures import ThreadPoolExecutor

from . import config, llm, prompts
from .judge import _passages, _plain
from .memory import CITATION, cited_ids
from .verify import _is_rule, in_text, particulars

SIZE = 1500   # characters of one passage


def _checkable(line):
    return bool(line.strip()) and not line.lstrip().startswith("#") and not _is_rule(line)


def _terms(text):
    text = re.sub(CITATION, " ", text.lower())
    return {t for t in (w.strip(".,-") for w in re.findall(r"[a-z0-9][\w.,%]*", text)) if len(t) >= 4 or t[:1].isdigit()}


def _show(passages):
    """{source number: [passages]} as text for the model."""
    return "\n\n".join(f"=== Source [{n}] ===\n" + "\n[...]\n".join(dict.fromkeys(p)) for n, p in passages.items())


def _first(line, pages):
    each = config.CHECK_CHARS // len(pages)
    return {n: [text] if len(text) <= each else _passages(text, line, size=SIZE, top=max(1, each // SIZE))
            for n, text in pages.items()}


def _second(doubts, cited, pages):
    """What the doubts, (words, why) pairs, are settled with: each page the line cites, whole if it
    fits its share of the room and otherwise its opening and the parts nearest to the doubts; and the
    nearest part of the two other pages that have most of the doubted words close together."""
    shown, each = {}, config.CHECK_PAGE_CHARS // len(cited)
    for n in cited:
        text = pages[n]
        if len(text) > each:
            near = max(1, (each - each // 4) // SIZE // (2 * len(doubts)))
            text = [text[: each // 4]] + [p for words, why in doubts for about in (words, f"{words} {why}")
                                          for p in _passages(pages[n], about, size=SIZE, top=near)]
        shown[n] = [text] if isinstance(text, str) else text
    for words, _ in doubts:
        terms, others = _terms(words), []
        for n in pages if terms else ():
            if n not in cited:
                best = _passages(pages[n], words, size=SIZE, top=1)[0]
                share = len(terms & _terms(best)) / len(terms)
                if share >= 0.6:
                    others.append((share, n, best))
        for _, n, passage in sorted(others, reverse=True)[:2]:
            shown.setdefault(n, []).append(passage)
    return shown


def _find(words, line):
    """The words as they stand in the line, whatever its spacing; None if they are not there."""
    pieces = [re.escape(w) for w in str(words).split()]
    m = re.search(r"\s+".join(pieces), line) if pieces else None
    return m.group(0) if m else None


def _rows(reply, key):
    return [r for r in (reply.get(key) if isinstance(reply.get(key), list) else []) if isinstance(r, dict)]


def _quoted(quote, text):
    pieces = [q for q in (_plain(p) for p in re.split(r"\.\.\.|\u2026", str(quote or ""))) if q]
    return bool(pieces) and all(q in text for q in pieces)


def _on_page(words, pages):
    """Are the particulars of these words (figures, dates, names in code) all on one of the pages?
    Then "absent" only says that the checker did not see them."""
    names = [w.lower() for w in re.findall(r"`([^`]+)`", words)]
    figures = particulars(words)
    return bool(names or figures) and any(
        all(n in p for n in names) and all(in_text(k, v, p) for k, v in figures) for p in pages)


def _holds(line, verdict, words, pages, shown):
    """May a settled doubt change the line?"""
    kind = str(verdict.get("verdict", "")).strip().lower()
    if kind == "absent":
        # A sentence that cites nothing is the report's own reasoning: no page need say it.
        at = line.index(words)
        cites = any(cited_ids(line[a:b]) for a, b in _parts(line) if a < at + len(words) and at < b) or line.startswith("|")
        return cites and not _on_page(words, [_flat(pages[n]) for n in shown])
    if kind == "contradicted":
        return any(_quoted(verdict.get("quote"), _plain(pages[n])) for n in shown)
    if kind == "elsewhere":   # another page that was read says it: the line gains its citation
        n = str(verdict.get("source")).strip("[] ")
        return n.isdigit() and int(n) in shown and int(n) not in cited_ids(line) and \
            _quoted(verdict.get("quote"), _plain(pages[int(n)]))
    return False


def _flat(page):
    return re.sub(r"(?<=\d),(?=\d{3})", "", page.lower())


def _parts(line):
    """(start, end) of each sentence of a line, or of each cell of a table row."""
    marks = [m.start() for m in re.finditer(r"\|", line)] if line.startswith("|") else \
        [m.end() for m in re.finditer(r"[.!?](?:\s*\[[\d,\s\u2013-]+\])*[\"*)]*\s+(?=[A-Z0-9\"(*\[`])", line)]
    ends = sorted({0, *marks, len(line)})
    return list(zip(ends, ends[1:]))


def _merge(line, new, words):
    """The new line, with every change undone that is in a sentence no settled doubt is about. A
    sentence is taken over whole or not at all: half a correction does not read as a sentence."""
    old, put = re.findall(r"\s+|[^\s]+", line), re.findall(r"\s+|[^\s]+", new)
    starts, at = [], 0
    for t in old:
        starts.append(at)
        at += len(t)
    starts.append(at)
    named = [(line.index(w), line.index(w) + len(w)) for w in words]
    open_to = [(a, b) for a, b in _parts(line) if any(x < b and a < y for x, y in named)]
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, put, autojunk=False).get_opcodes():
        inside = any(starts[i1] <= b and starts[i2] >= a for a, b in open_to)
        out += put[j1:j2] if tag != "equal" and inside else old[i1:i2]
    return "".join(out)


def _acceptable(old, new, held, shown):
    """May the corrected line be kept? What it adds or drops has to be what the doubts were about."""
    if old.startswith("|") and new.count("|") != old.count("|"):
        return False
    if set(cited_ids(new)) - set(cited_ids(old)) - set(shown) or not cited_ids(new):
        return False
    if len(new) > len(old) * 1.5 + 150:
        return False
    had, has = particulars(old), particulars(new)
    quotes, doubted = _flat(" ".join(h["quote"] for h in held)), _flat(" ".join(h["words"] for h in held))
    return all(p in had or in_text(*p, quotes) for p in has) and all(p in has or in_text(*p, doubted) for p in had)


def check_line(line, cited, pages, chat_json):
    """(the line to keep, [what was changed and why])."""
    def ask(system, shown, more="", line=line):
        return chat_json(system, f"{_show(shown)}\n\n=== The line ===\n{line.strip()}{more}",
                         model=config.CHECK_MODEL, temperature=0, max_tokens=config.CHECK_TOKENS,
                         effort=config.CHECK_EFFORT)
    found = _rows(ask(prompts.CHECK, _first(line, {n: pages[n] for n in cited})), "doubts")
    doubts = [(w, str(d.get("why", ""))) for d in found if (w := _find(d.get("words"), line))][:6]
    if not doubts:
        return line, []
    shown = _second(doubts, cited, pages)
    listed = "\n".join(f"{i}. \"{w}\" ({why})" for i, (w, why) in enumerate(doubts, 1))
    reply = ask(prompts.CHECK_AGAIN, shown, f"\n\n=== Doubts ===\n{listed}")
    held = []
    for v in _rows(reply, "doubts"):
        n = str(v.get("n")).strip()
        if n.isdigit() and 1 <= int(n) <= len(doubts) and _holds(line.strip(), v, doubts[int(n) - 1][0], pages, shown):
            held.append({"words": doubts[int(n) - 1][0], "verdict": str(v["verdict"]).strip().lower(),
                         "quote": str(v.get("quote") or "")[:400], "why": str(v.get("why") or "")[:400]})
    new = " ".join(str(reply.get("line") or "").split())
    if not held or not new:
        return line, []
    indent = line[: len(line) - len(line.lstrip())]
    new = _merge(line.strip(), new, [h["words"] for h in held])
    if new == line.strip() or not _acceptable(line.strip(), new, held, shown):
        return line, []
    again = _rows(ask(prompts.CHECK, shown, line=new), "doubts")
    if any((w := _find(d.get("words"), new)) and w not in line for d in again):
        return line, []   # the correction brought in a fault of its own
    return indent + new, held


def check_report(body, workspace, chat_json=llm.chat_json):
    """(the corrected body, a record of what was checked and changed)."""
    lines = body.splitlines()
    pages = {s["id"]: workspace.text(s["id"]) for s in workspace.sources}
    cited = {i: [n for n in cited_ids(line) if n in pages][:6] for i, line in enumerate(lines) if _checkable(line)}
    work = [i for i, ids in cited.items() if ids]

    def one(i):
        try:
            return i, check_line(lines[i], cited[i], pages, chat_json)
        except Exception:   # no answer, or the cap: the draft's line stands
            return i, None

    changes, unchecked = [], 0
    with ThreadPoolExecutor(config.CHECK_WORKERS) as pool:
        for i, got in pool.map(one, work):
            if got is None:
                unchecked += 1
            elif got[1]:
                changes.append({"line": i, "before": lines[i], "after": got[0], "changes": got[1]})
    for c in changes:
        lines[c["line"]] = c["after"]
    echoes = _uncited(lines, [i for i in cited if not cited_ids(lines[i]) and i not in work],
                      [c for c in changes if any(x["verdict"] != "elsewhere" for x in c["changes"])], chat_json)
    return "\n".join(lines), {
        "cited_lines": len(work), "not_checked": unchecked, "changed": changes, "uncited_changed": echoes}


def _uncited(lines, where, changes, chat_json):
    """Bring lines without a citation in line with the corrections. Changes `lines`."""
    if not changes or not where:
        return []
    user = ("=== Corrections ===\n" + "\n\n".join(
        f"Was: {c['before'].strip()}\nNow: {c['after'].strip()}" for c in changes) +
        "\n\n=== Lines ===\n" + "\n".join(f"{n}. {lines[i].strip()}" for n, i in enumerate(where, 1)))
    try:
        got = _rows(chat_json(prompts.CHECK_UNCITED, user, model=config.CHECK_MODEL, temperature=0,
                              max_tokens=config.CHECK_TOKENS, effort=config.CHECK_EFFORT), "lines")
    except Exception:
        return []
    out, known = [], _flat(" ".join(c["after"] for c in changes))
    for item in got:
        try:
            n = int(item.get("n"))
            i = where[n - 1] if n > 0 else None
        except (TypeError, ValueError, IndexError):
            continue
        words = None if i is None else _find(item.get("words"), lines[i])
        put = " ".join(str(item.get("replacement") or "").split())
        if not words or put == words or "|" in put or cited_ids(put) or len(put) > len(words) * 2 + 120 or \
                any(not in_text(k, v, known) and (k, v) not in particulars(words) for k, v in particulars(put)):
            continue
        new = re.sub(r"(?<=\S)  +", " ", lines[i].replace(words, put, 1))
        out.append({"line": i, "before": lines[i], "after": new})
        lines[i] = new
    return out
