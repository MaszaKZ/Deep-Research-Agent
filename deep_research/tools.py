"""The agent's tools, and the folder a run keeps its files in.

Two tools reach the web: web_search returns titles, links and snippets;
web_fetch reads a page. Every fetched document is saved to a file (whole, up to 60 PDF pages
or 8 MB, beyond which the saved text says it was cut) and
shown one page at a time, and find_in_page searches the saved file by keyword,
so a long document never has to be cut off or pushed whole into the prompt.

Whatever the model sends as input, a tool answers with text: a failure is
something for the model to read and act on, never an exception in the loop."""
import codecs
import io
import ipaddress
import json
import re
import shutil
import socket
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from . import config

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

DESCRIPTIONS = {
    "web_search": 'Search the web. Input: {"query": "...", "page": 1}. Returns titles, links and '
                  "short snippets only; a snippet is not the page. Ask for page 2, 3 ... to see more results.",
    "web_fetch": 'Read a web page or PDF. Input: {"url": "..."}. The document is saved as a numbered '
                 "source and you get a digest of what it says on your question. To see its raw text "
                 'instead, add "page": 1 (then 2, 3 ...).',
    "find_in_page": 'Search a source you have already fetched. Input: {"source": 3, "keyword": "..."}. '
                    "Returns the lines that contain the keyword with the lines around them. Use it to "
                    "find a name, number or term in a long document, or to look again at a source "
                    "whose text is no longer in your history.",
}


_COMMON = {
    "notes": {"type": "array", "items": {"type": "string"},
              "description": "Facts learned from the latest result that the report will need, each "
                             "ending with its source number like [3]. May be empty."},
}


# The same field for a task that is carried out with commands, where there are no sources to cite.
_COMMON_TASK = {
    "notes": {"type": "array", "items": {"type": "string"},
              "description": "Results from the latest output that the final report will need: exact figures "
                             "as printed, file names, and what produced them. May be empty."},
}


_PLAN_STEP = {"type": "integer", "description": "The number of the research plan step this serves."}


def _schema(name, description, properties, required, common=None):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": {**(common or _COMMON), **properties},
                           "required": required}}


# The tools as declared to the model's API. "finish" is not a tool the program runs;
# choosing it ends the research.
SCHEMAS = [
    _schema("web_search", "Search the web. Returns titles, links and short snippets only; a snippet is not the page.",
            {"query": {"type": "string"},
             "page": {"type": "integer", "description": "Results page, from 1. Ask for 2, 3 ... to see more."},
             "plan_step": _PLAN_STEP},
            ["query"]),
    _schema("web_fetch", "Read up to three web pages or PDFs at once. Each is saved as a numbered source and "
                         "you get a digest of what it says on your question.",
            {"urls": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 3,
                      "description": "The addresses to read, usually several results of one search."},
             "looking_for": {"type": "string", "description": "What you want to learn from these pages. The "
                                                               "reader who makes the digests is told."},
             "page": {"type": "integer", "description": "Leave out for digests. With a single address, give 1, 2, "
                                                        "3 ... to see that document's raw text one page at a time."},
             "plan_step": _PLAN_STEP},
            ["urls"]),
    _schema("find_in_page", "Search a source you have already fetched for a keyword. Returns the lines that "
                            "contain it with the lines around them: for finding a name, number or term, or "
                            "looking again at a source whose text is no longer in your history.",
            {"source": {"type": "integer", "description": "The source number."}, "keyword": {"type": "string"}},
            ["source", "keyword"]),
    _schema("finish", "You have enough for every part of the plan, or more searching is finding nothing new. "
                      "A separate step then writes the report from your notes and sources.", {}, []),
]


class Workspace:
    """A run's folder: fetched documents, the step log, and the list of sources.

    `fresh=True` empties the folder first, so a rerun never inherits the
    sources, steps or notes of the run before it."""

    def __init__(self, path, fresh=False):
        self.path = Path(path)
        if fresh and self.path.exists():
            shutil.rmtree(self.path)
        (self.path / "pages").mkdir(parents=True, exist_ok=True)
        (self.path / "steps").mkdir(exist_ok=True)
        self.sources = []
        f = self.path / "sources.json"
        if f.exists():
            self.sources = json.loads(f.read_text(encoding="utf-8"))

    def add_source(self, url, title, text):
        for s in self.sources:
            if s["url"] == url:
                return s
        s = {"id": len(self.sources) + 1, "url": url, "title": title, "chars": len(text)}
        self.sources.append(s)
        write_text(self.path / "pages" / f"{s['id']}.txt", text)
        write_text(self.path / "sources.json", json.dumps(self.sources, indent=1))
        return s

    def tag(self, source, plan_step):
        """Record that a source was read for a step of the research plan."""
        steps = source.setdefault("plan_steps", [])
        if plan_step not in steps:
            steps.append(plan_step)
            write_text(self.path / "sources.json", json.dumps(self.sources, indent=1))

    def source(self, ref):
        """A source by its number or its URL, or None."""
        for s in self.sources:
            if str(ref).strip().strip("[]") == str(s["id"]) or ref == s["url"]:
                return s
        return None

    def text(self, source_id):
        return (self.path / "pages" / f"{source_id}.txt").read_text(encoding="utf-8")


def write_text(path, text):
    """Write UTF-8, replacing anything that cannot be encoded (a model reply can
    contain half of a surrogate pair)."""
    Path(path).write_bytes(text.encode("utf-8", "replace"))


def _is_public(url):
    """Only http(s) addresses that resolve outside this machine and its network."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except (OSError, UnicodeError):
        return False
    return all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


def _html_text(data, charset=None):
    """(title, text) from the bytes of an HTML page. Without a declared charset
    the parser works it out from the page itself."""
    soup = BeautifulSoup(data, "lxml", from_encoding=charset)
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form", "iframe"]):
        tag.decompose()
    body = soup.find("main") or soup.body or soup
    lines = [re.sub(r"\s+", " ", line).strip() for line in body.get_text("\n").splitlines()]
    return title, "\n".join(line for line in lines if line)


PDF_PAGES = 60
CUT_MARK = "[The saved copy of this document stops here."


def _pdf_text(data):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    pages = [p.extract_text() or "" for p in reader.pages[:PDF_PAGES]]
    title = (reader.metadata.title if reader.metadata else "") or ""
    text = "\n".join(pages)
    if len(reader.pages) > PDF_PAGES:
        text += f"\n{CUT_MARK} It has {len(reader.pages)} pages; the first {PDF_PAGES} were saved.]"
    return title, text


def _get(url):
    """(headers, bytes, truncated) for a public address. Every redirect is
    checked before it is followed, so a public page cannot hand the request on
    to this machine or its network. Raises ValueError with the reason."""
    deadline = time.monotonic() + config.FETCH_SECONDS
    r = None
    try:
        for _ in range(6):
            if not _is_public(url):
                raise ValueError("is not a public http(s) address")
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=config.FETCH_TIMEOUT,
                             stream=True, allow_redirects=False)
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                r.close()
                continue
            break
        else:
            raise ValueError("redirects too many times")
        r.raise_for_status()
        data = b""
        for chunk in r.iter_content(65536):
            data += chunk
            if len(data) > config.FETCH_MAX_BYTES:
                return r.headers, data[:config.FETCH_MAX_BYTES], True
            if time.monotonic() > deadline:
                raise ValueError("took too long to download")
        return r.headers, data, False
    except requests.RequestException as e:
        raise ValueError(f"could not be fetched ({e.__class__.__name__}: {str(e)[:120]})")
    finally:
        if r is not None:
            r.close()


def download(url):
    """(title, text) of a page or PDF. Raises ValueError with a reason the model can act on."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("is not a web address")
    headers, data, truncated = _get(url.strip())
    kind = headers.get("content-type", "").lower()
    if "pdf" in kind or data[:5] == b"%PDF-":
        if truncated:
            raise ValueError(f"is a PDF larger than {config.FETCH_MAX_BYTES // 1_000_000} MB")
        try:
            title, text = _pdf_text(data)
        except Exception as e:
            raise ValueError(f"is a PDF that could not be read ({e.__class__.__name__})")
    elif "html" in kind or "text" in kind or not kind:
        declared = re.search(r"charset=([\w.-]+)", kind)
        try:
            charset = codecs.lookup(declared.group(1)).name if declared else None
        except LookupError:
            charset = None
        title, text = _html_text(data, charset)
        if truncated:
            text += f"\n{CUT_MARK} It is larger than {config.FETCH_MAX_BYTES // 1_000_000} MB; only that much was read.]"
    else:
        raise ValueError(f"is not text (content type {kind})")
    if len(text) < 200:
        raise ValueError("returned almost no text (it may need JavaScript or a login)")
    return title or url, text


def search(query, page=1):
    """[{title, url, snippet}]. An empty list means the search ran and found nothing;
    ValueError means it could not be run at all.

    The search API is asked first. If it fails, public search pages are scraped instead.
    How each search was answered is counted in llm.usage.searches, so a run's record shows
    whether its searches worked."""
    from . import llm
    count = lambda how: llm.usage.searches.__setitem__(how, llm.usage.searches.get(how, 0) + 1)
    per, most = config.SEARCH_RESULTS, 25
    if config.SEARCH_PROVIDER == "api":
        # The API has no pages. Page 2 is the second eight of a larger search, which is asked
        # for once and kept, so that looking at a later page is not billed again in full.
        have, asked = _api_results.get(query, ([], 0))
        want = min(most, per * page)
        try:
            if asked < want and len(have) >= asked:   # not yet asked for this many, and it had more to give
                have, asked = llm.web_search(query, want), want
                _api_results[query] = (have, asked)
            hits = have[(page - 1) * per: page * per]
            count("api" if hits else "none")
            return hits
        except llm.BudgetExceeded:
            pass                       # the run's spending cap is reached: scraping is free
        except Exception as e:         # the API failed: say why in the run's record, then scrape
            llm.usage.search_error = f"{e.__class__.__name__}: {str(e)[:160]}"
            count("api_failed")
    try:
        hits = _scrape(query, page)
    except ValueError:
        count("failed")
        raise
    count("scraped" if hits else "none")
    return hits


_api_results = {}   # query -> (results the search API gave, how many were asked for)


def _scrape(query, page):
    from ddgs import DDGS
    return _search_backends(lambda backend: DDGS(timeout=config.SEARCH_TIMEOUT).text(
        query, max_results=config.SEARCH_RESULTS, page=page, backend=backend))


def _search_backends(ask, pause=1.0):
    """Try each backend in turn, for SEARCH_ROUNDS rounds, until one gives links."""
    errors = answered = 0
    for attempt in range(config.SEARCH_ROUNDS):
        if attempt:
            time.sleep(pause)
        for backend in config.SEARCH_BACKENDS:
            try:
                raw = ask(backend.strip())
            except Exception as e:
                # the package reports "no results" as an exception too
                if "no results" in str(e).lower():
                    answered += 1
                else:
                    errors += 1
                continue
            answered += 1
            # some backends return their own redirect paths instead of links; those are unusable
            hits = [{"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
                    for r in raw if str(r.get("href", "")).startswith("http")]
            if hits:
                return hits
    if errors and not answered:
        raise ValueError(f"all {len(config.SEARCH_BACKENDS)} search backends failed")
    return []


def _whole(value, name="page"):
    """A whole number of at least 1 from what the model sent: 2, "2" or 2.0."""
    try:
        number = float(value)
        if number != int(number):
            raise ValueError
        return max(1, int(number))
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be a whole number, not {value!r}")


class Tools:
    def __init__(self, workspace, search_fn=search, download_fn=download, reader=None, terminal=None):
        """`reader(title, text) -> digest` condenses a fetched document; without one,
        a fetch returns the document's first page. With a `terminal` (terminal.Terminal),
        run_command and write_file are tools too."""
        self.terminal = terminal
        self.ws = workspace
        self._search = search_fn
        self._download = download_fn
        self._reader = reader

    def call(self, action, args):
        """Run a tool and return what the model will read. Failures come back as text."""
        fn = {"web_search": self.web_search, "web_fetch": self.web_fetch,
              "find_in_page": self.find_in_page}.get(action)
        described = dict(DESCRIPTIONS)
        if self.terminal is not None:
            from .terminal import DESCRIPTIONS as more
            described.update(more)
            fn = {"run_command": self.terminal.run_command, "write_file": self.terminal.write_file}.get(action, fn)
        if fn is None:
            return f"Unknown action {action!r}. Valid actions: {', '.join(described)}, finish."
        if not isinstance(args, dict):
            return f"The input for {action} must be a JSON object."
        try:
            return fn(**args)
        except TypeError as e:
            return f"Wrong input for {action}: {e}. Expected: {described[action]}"
        except Exception as e:
            return f"{action} could not use that input ({e}). Expected: {described[action]}"

    def web_search(self, query, page=1):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be text")
        page = _whole(page)
        try:
            hits = self._search(query, page)
        except ValueError as e:
            return (f"The search service could not be reached ({e}). This is not about your wording. "
                    "Try once more; if it fails again, work from the sources you have or finish.")
        if not hits:
            return (f'No results for "{query}" (page {page}). Try different words once; if searches '
                    "keep coming back empty the search service may be refusing requests, so work "
                    "from the sources you have.")
        lines = [f'Results for "{query}" (page {page}):']
        for i, h in enumerate(hits, 1):
            lines.append(f"{i}. {h['title']}\n   {h['url']}\n   {h['snippet']}")
        lines.append(f"For more results, search again with page {page + 1}.")
        return "\n".join(lines)

    def web_fetch(self, url=None, page=None, urls=None):
        wanted = list(urls) if isinstance(urls, list) else ([urls] if isinstance(urls, str) else [])
        wanted = wanted or ([url] if url is not None else [])
        if not wanted or not all(isinstance(u, str) and u.strip() for u in wanted):
            raise ValueError("urls must be a list of one to three web addresses")
        wanted = list(dict.fromkeys(u.strip() for u in wanted))
        if len(wanted) == 1:
            return self._fetch_one(wanted[0], page)
        left_out = wanted[config.FETCH_BATCH:]
        out = "\n\n==========\n\n".join(self._fetch_one(u, None) for u in wanted[:config.FETCH_BATCH])
        if left_out:
            out += f"\n\n(Only {config.FETCH_BATCH} pages are read at once; not read: {', '.join(left_out)})"
        return out

    def _fetch_one(self, url, page=None):
        digest_wanted = page is None and self._reader is not None
        page = _whole(1 if page is None else page)
        s = self.ws.source(url)
        if s is None:
            try:
                title, text = self._download(url)
            except ValueError as e:
                return f"{url} {e}. Choose another result."
            s = self.ws.add_source(url, title, text)
        text = self.ws.text(s["id"])
        pages = max(1, -(-len(text) // config.PAGE_CHARS))
        if digest_wanted:
            digest = self._digest(s, text)
            if digest:
                share = ("" if len(text) <= config.READER_CHARS else
                         f"It was made from the opening and the passages nearest the question it was first "
                         f"opened for, at most {config.READER_CHARS} of the {len(text)} characters; it says "
                         "nothing of the rest. ")
                return (f"[source {s['id']}] {s['title']}\n{s['url']}\n"
                        f"Digest of the document ({len(text)} characters, {pages} pages of raw text). {share}"
                        f'find_in_page with source {s["id"]} searches its exact wording; '
                        f'web_fetch with "page": 1 shows the raw text.\n\n{digest}')
        page = min(page, pages)
        part = text[(page - 1) * config.PAGE_CHARS: page * config.PAGE_CHARS]
        more = (f"web_fetch with page {page + 1} reads on; " if page < pages else "") + \
            f'find_in_page with source {s["id"]} searches the whole document.'
        return f"[source {s['id']}] {s['title']}\n{s['url']}\nPage {page} of {pages}. {more}\n\n{part}"

    def _digest(self, s, text):
        """The reader's digest of a source, made once and kept beside the page. None if it cannot be made."""
        path = self.ws.path / "pages" / f"{s['id']}.digest.txt"
        if path.exists():
            return path.read_text(encoding="utf-8")
        try:
            digest = self._reader(s["title"], text).strip()
        except Exception:  # the reader is a model call; without it the raw page is still there
            return None
        if digest:
            write_text(path, digest)
        return digest or None

    def find_in_page(self, source, keyword, context=2, limit=8):
        keyword = str(keyword)
        if not keyword.strip():
            raise ValueError("keyword must not be empty")
        s = self.ws.source(source)
        if s is None:
            return f"No source {source!r}. Fetch the page first; sources so far: " + \
                (", ".join(str(x["id"]) for x in self.ws.sources) or "none")
        lines = self.ws.text(s["id"]).splitlines()
        hits = [i for i, line in enumerate(lines) if keyword.lower() in line.lower()]
        if not hits:
            partial = (" Only the first part of this document was saved, so this says nothing about the rest."
                       if CUT_MARK in lines[-1:] or any(CUT_MARK in line for line in lines[-2:]) else "")
            return f'"{keyword}" does not appear in source {s["id"]}.{partial}'

        def clip(i, width=400):  # a line can be a whole document; show the part around the keyword
            line = lines[i]
            if len(line) <= width:
                return line
            at = max(0, line.lower().find(keyword.lower()))
            start = max(0, at - width // 2)
            return ("..." if start else "") + line[start: start + width] + "..."

        out = [f'"{keyword}" appears on {len(hits)} lines of source {s["id"]} ({s["title"]}).']
        shown_to = -1
        for i in hits[:limit]:
            lo = max(i - context, shown_to + 1)
            hi = min(i + context, len(lines) - 1)
            if lo <= hi:
                out.append("...\n" + "\n".join(clip(j) for j in range(lo, hi + 1)))
                shown_to = hi
        if len(hits) > limit:
            out.append(f"({len(hits) - limit} more lines not shown; use a more specific keyword.)")
        return "\n".join(out)[:config.PAGE_CHARS]
