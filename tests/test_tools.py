"""The web tools: searching, downloading, reading, and the same over MCP. No network."""
import json

import pytest

from deep_research import config, llm, tools as tools_module
from deep_research.tools import Tools, download
from helpers import PAGE, reply, JsonResponse


# -- tools -----------------------------------------------------------------
def test_fetch_is_paged_and_saved_once(ws, tools):
    first = tools.call("web_fetch", {"url": "https://example.com/a"})
    assert "[source 1]" in first and "Page 1 of" in first and "Line 1:" in first
    assert "Line 800:" not in first
    second = tools.call("web_fetch", {"url": "https://example.com/a", "page": 2})
    assert "Page 2 of" in second and second != first
    assert len(ws.sources) == 1
    last = tools.call("web_fetch", {"url": "https://example.com/a", "page": 999})
    assert "Line 800:" in last  # a page past the end gives the last page


def test_find_in_page_reaches_text_beyond_the_first_page(tools):
    tools.call("web_fetch", {"url": "https://example.com/a"})
    out = tools.call("find_in_page", {"source": 1, "keyword": "costs 777 dollars"})
    assert "Line 777:" in out and "Line 776:" in out and "Line 778:" in out
    assert "does not appear" in tools.call("find_in_page", {"source": 1, "keyword": "zebra"})
    assert "No source" in tools.call("find_in_page", {"source": 9, "keyword": "x"})


def test_find_in_page_output_is_bounded_on_a_one_line_document(ws):
    huge = "x" * 500_000 + " needle " + "y" * 500_000
    t = Tools(ws, download_fn=lambda url: ("Minified", huge))
    t.call("web_fetch", {"url": "https://example.com/min"})
    out = t.call("find_in_page", {"source": 1, "keyword": "needle"})
    assert "needle" in out and len(out) < 1000


def test_tool_failures_come_back_as_text(tools):
    assert "could not be fetched" in tools.call("web_fetch", {"url": "https://bad.example.com"})
    assert "Unknown action" in tools.call("delete_everything", {})
    assert "Wrong input" in tools.call("web_search", {"q": "x"})
    assert "must be a JSON object" in tools.call("web_search", "x")


@pytest.mark.parametrize("action,args", [
    ("web_fetch", {"url": "https://example.com/a", "page": "two"}),
    ("web_fetch", {"url": "https://example.com/a", "page": 1e999}),
    ("web_fetch", {"url": "https://example.com/a", "page": [2]}),
    ("web_fetch", {"url": ["https://example.com/a"]}),
    ("web_fetch", {"url": 5}),
    ("web_search", {"query": "x", "page": "next"}),
    ("web_search", {"query": None}),
    ("find_in_page", {"source": 1, "keyword": ""}),
])
def test_malformed_inputs_never_raise(tools, action, args):
    out = tools.call(action, args)
    assert isinstance(out, str) and "Expected:" in out


def test_page_given_as_text_or_float_is_accepted(tools):
    assert "Page 2 of" in tools.call("web_fetch", {"url": "https://example.com/a", "page": "2"})
    assert "Page 2 of" in tools.call("web_fetch", {"url": "https://example.com/a", "page": 2.0})


def test_a_search_outage_is_not_reported_as_no_results(ws):
    def down(query, page=1):
        raise ValueError("duckduckgo: ConnectError; bing: ConnectError")

    out = Tools(ws, search_fn=down).call("web_search", {"query": "x"})
    assert "could not be reached" in out and "No results" not in out


# -- downloading -----------------------------------------------------------
class FakeResponse:
    def __init__(self, status=200, headers=None, body=b"", chunks=None):
        self.status_code, self.headers = status, headers or {}
        self._chunks = chunks if chunks is not None else [body]
        self.closed = False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise tools_module.requests.HTTPError(f"{self.status_code}")

    def iter_content(self, size):
        yield from self._chunks

    def close(self):
        self.closed = True


def serve(monkeypatch, pages, public=lambda url: "internal" not in url and "127.0.0.1" not in url):
    """Make requests.get answer from `pages` ({url: FakeResponse}) and record what was asked for."""
    asked = []

    def get(url, **kw):
        asked.append(url)
        assert kw.get("allow_redirects") is False  # redirects must be followed by hand
        return pages[url]

    monkeypatch.setattr(tools_module.requests, "get", get)
    monkeypatch.setattr(tools_module, "_is_public", public)
    return asked


def html(text, head=""):
    return f"<html><head><title>T</title>{head}</head><body><p>{text}</p></body></html>"


def test_local_addresses_are_refused():
    for url in ("http://127.0.0.1:8000/", "http://localhost/", "file:///etc/passwd", "http://192.168.1.1/"):
        with pytest.raises(ValueError):
            download(url)


def test_a_redirect_to_a_local_address_is_not_followed(monkeypatch):
    asked = serve(monkeypatch, {
        "https://public.example/a": FakeResponse(302, {"location": "http://127.0.0.1:8080/admin"}),
        "http://127.0.0.1:8080/admin": FakeResponse(200, {"content-type": "text/html"}, b"secret " * 100),
    })
    with pytest.raises(ValueError, match="not a public"):
        download("https://public.example/a")
    assert asked == ["https://public.example/a"]  # the local address was never requested


def test_a_redirect_to_a_public_address_is_followed(monkeypatch):
    serve(monkeypatch, {
        "https://public.example/a": FakeResponse(301, {"location": "/b"}),
        "https://public.example/b": FakeResponse(200, {"content-type": "text/html"},
                                                  html("word " * 100).encode()),
    })
    title, text = download("https://public.example/a")
    assert title == "T" and text.count("word") == 100


def test_utf8_page_without_a_declared_charset_is_read_correctly(monkeypatch):
    body = html("Zürich café costs €5. " * 20, head='<meta charset="utf-8">').encode("utf-8")
    serve(monkeypatch, {"https://public.example/u": FakeResponse(200, {"content-type": "text/html"}, body)})
    _, text = download("https://public.example/u")
    assert "Zürich café costs €5." in text


def test_an_unknown_charset_name_does_not_crash(monkeypatch):
    body = html("plain text " * 40).encode()
    serve(monkeypatch, {"https://public.example/c": FakeResponse(
        200, {"content-type": "text/html; charset=bogus-9"}, body)})
    assert "plain text" in download("https://public.example/c")[1]


def test_download_stops_at_the_size_cap(monkeypatch):
    monkeypatch.setattr(config, "FETCH_MAX_BYTES", 5000)
    chunks = [b"<html><body><p>"] + [b"a word " * 200] * 50  # far more than the cap
    serve(monkeypatch, {"https://public.example/big": FakeResponse(
        200, {"content-type": "text/html"}, chunks=chunks)})
    _, text = download("https://public.example/big")
    assert len(text) <= 5100 and "The saved copy of this document stops here" in text   # and it says so


def test_a_dropped_connection_is_a_reason_not_a_crash(monkeypatch):
    def broken():
        yield b"<html>"
        raise tools_module.requests.exceptions.ChunkedEncodingError("reset")

    serve(monkeypatch, {"https://public.example/x": FakeResponse(
        200, {"content-type": "text/html"}, chunks=broken())})
    with pytest.raises(ValueError, match="could not be fetched"):
        download("https://public.example/x")


# -- search backends -------------------------------------------------------
def test_search_moves_on_from_backends_that_fail_or_return_unusable_links(monkeypatch):
    monkeypatch.setattr(config, "SEARCH_BACKENDS", ["a", "b", "c"])
    asked = []

    def ask(backend):
        asked.append(backend)
        if backend == "a":
            raise RuntimeError("No results found.")
        if backend == "b":
            return [{"title": "wrapped", "href": "/go/v1/abc", "body": ""}]
        return [{"title": "Good", "href": "https://example.com", "body": "s"}]

    assert tools_module._search_backends(ask) == [{"title": "Good", "url": "https://example.com", "snippet": "s"}]
    assert asked == ["a", "b", "c"]


def test_search_tries_a_second_round_then_tells_empty_from_unreachable(monkeypatch):
    monkeypatch.setattr(config, "SEARCH_BACKENDS", ["a", "b"])
    asked = []

    def nothing(backend):
        asked.append(backend)
        raise RuntimeError("No results found.")

    assert tools_module._search_backends(nothing, pause=0) == [] and asked == ["a", "b", "a", "b"]

    def down(backend):
        raise ConnectionError("network unreachable")

    with pytest.raises(ValueError, match="search backends failed"):
        tools_module._search_backends(down, pause=0)


# -- breadth: several pages per fetch --------------------------------------
def test_one_fetch_reads_several_pages_and_leaves_out_the_rest(ws):
    t = Tools(ws, download_fn=lambda url: (f"Title of {url[-1]}", PAGE), reader=lambda title, text: f"digest of {title}")
    out = t.call("web_fetch", {"urls": [f"https://example.com/{c}" for c in "abcd"] + ["https://example.com/a"]})
    assert [f"[source {i}]" in out for i in (1, 2, 3)] == [True] * 3 and "[source 4]" not in out
    assert "digest of Title of c" in out and "not read: https://example.com/d" in out
    assert len(ws.sources) == 3
    assert "Page 2 of" in t.call("web_fetch", {"urls": ["https://example.com/a"], "page": 2})   # raw text, one address
    assert "Expected:" in t.call("web_fetch", {"urls": []}) and "Expected:" in t.call("web_fetch", {"urls": [5]})
    assert "[source 1]" in t.call("web_fetch", {"url": "https://example.com/a"})                # the old input still works


# -- search: the API first, scraping behind it -----------------------------
def plugin_reply(results, cost=0.002):
    """A chat completion as the web plugin returns it: the results are annotations on the message."""
    return {"choices": [{"finish_reason": "length", "message": {"content": "an answer nobody reads", "annotations": [
                {"type": "url_citation", "url_citation": {"url": u, "title": t, "content": c, "start_index": 0, "end_index": 0}}
                for u, t, c in results]}}],
            "usage": {"prompt_tokens": 6000, "completion_tokens": 16, "cost": cost}}


def test_api_search_uses_the_engine_s_own_links_titles_and_text(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    llm.usage.reset()
    sent = {}
    long_text = "Nothing about it here. " * 40 + "Widget prices rose to 17 dollars in Ruritania last year. " + "More filler follows. " * 40
    def post(url, headers=None, json=None, timeout=None):
        sent.update(url=url, body=json)
        return JsonResponse(plugin_reply([("https://a.example/x", "  A   title ", "## Short **text** about widgets"),
                                          ("https://b.example/y", "B", long_text), ("not a link", "C", "c")]))
    monkeypatch.setattr(llm.requests, "post", post)
    hits = llm.web_search("widget prices Ruritania", 8)
    assert [(h["url"], h["title"]) for h in hits] == [("https://a.example/x", "A title"), ("https://b.example/y", "B")]
    assert hits[0]["snippet"] == "Short text about widgets"
    assert "17 dollars in Ruritania" in hits[1]["snippet"] and len(hits[1]["snippet"]) < 320   # the relevant part, not the start
    plugin = sent["body"]["plugins"][0]
    assert sent["url"].endswith("/chat/completions") and sent["body"]["messages"][0]["content"] == "widget prices Ruritania"
    assert (plugin["id"], plugin["max_results"], plugin["mode"]) == ("web", 8, config.SEARCH_MODE)
    assert sent["body"]["max_tokens"] <= 16            # the model's reply is not wanted
    assert llm.usage.cost == 0.002 and llm.usage.calls == 1


def test_api_search_gives_each_page_once_and_tells_failure_from_no_results(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    llm.usage.reset()
    replies = [JsonResponse(plugin_reply([("https://www.a.example/x", "A", "a"), ("https://a.example/x/", "A again", "a"),
                                          ("https://a.example/x#part", "A part", "a"), ("https://b.example/y?utm_source=z", "B", "b")])),
               JsonResponse(plugin_reply([])), JsonResponse({"error": {"message": "engine unavailable"}}), JsonResponse({}, status=402)]
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: replies.pop(0))
    assert [(h["url"], h["title"]) for h in llm.web_search("q", 8)] == [("https://www.a.example/x", "A"), ("https://b.example/y?utm_source=z", "B")]
    assert llm.web_search("q", 8) == []                # the search ran and found nothing
    for _ in range(2):                                 # the search did not run
        with pytest.raises(RuntimeError):
            llm.web_search("q", 8)
    llm.usage.reset(limit=0.01)
    llm.usage.cost = 0.02
    with pytest.raises(llm.BudgetExceeded):
        llm.web_search("q", 8)
    llm.usage.reset()


def test_search_uses_the_api_then_falls_back_to_scraping_and_counts_both(monkeypatch):
    llm.usage.reset()
    monkeypatch.setattr(config, "SEARCH_PROVIDER", "api")
    monkeypatch.setattr(config, "SEARCH_RESULTS", 2)
    asked = []
    def api(query, n):
        asked.append(n)
        return [{"url": f"https://e.example/{i}", "title": str(i), "snippet": ""} for i in range(n)]
    monkeypatch.setattr(llm, "web_search", api)
    monkeypatch.setattr(tools_module, "_scrape", lambda q, p: [{"url": "https://s.example", "title": "S", "snippet": ""}])
    tools_module._api_results.clear()
    assert [h["title"] for h in tools_module.search("q")] == ["0", "1"]
    assert [h["title"] for h in tools_module.search("q", page=2)] == ["2", "3"] and asked == [2, 4]   # page 2 of the API
    assert [h["title"] for h in tools_module.search("q")] == ["0", "1"] and asked == [2, 4]           # kept, not asked again
    def broken(query, n):
        raise RuntimeError("search HTTP 500")
    monkeypatch.setattr(llm, "web_search", broken)
    assert tools_module.search("other")[0]["title"] == "S"
    assert "search HTTP 500" in llm.usage.as_dict()["search_api_error"]     # the reason is kept
    def capped(query, n):
        raise llm.BudgetExceeded("cap")
    monkeypatch.setattr(llm, "web_search", capped)
    assert tools_module.search("third")[0]["title"] == "S"                  # at the cap, scraping still works
    monkeypatch.setattr(config, "SEARCH_PROVIDER", "scrape")
    assert tools_module.search("q")[0]["title"] == "S"
    def down(q, p):
        raise ValueError("all backends failed")
    monkeypatch.setattr(tools_module, "_scrape", down)
    with pytest.raises(ValueError):
        tools_module.search("q")
    assert llm.usage.searches == {"api": 3, "api_failed": 1, "scraped": 3, "failed": 1}


def test_an_api_that_has_no_more_results_is_not_asked_or_billed_again(monkeypatch):
    llm.usage.reset()
    monkeypatch.setattr(config, "SEARCH_PROVIDER", "api")
    monkeypatch.setattr(config, "SEARCH_RESULTS", 8)
    tools_module._api_results.clear()
    asked = []
    def api(query, n):   # this engine has ten results however many are asked for
        asked.append(n)
        return [{"url": f"https://e.example/{i}", "title": str(i), "snippet": ""} for i in range(10)]
    monkeypatch.setattr(llm, "web_search", api)
    monkeypatch.setattr(tools_module, "_scrape", lambda q, p: pytest.fail("a later page must not come from another engine"))
    assert len(tools_module.search("q")) == 8 and len(tools_module.search("q", page=2)) == 2
    assert tools_module.search("q", page=3) == [] and tools_module.search("q", page=5) == []
    assert asked == [8, 16] and llm.usage.searches == {"api": 2, "none": 2}


def test_a_reply_that_does_not_say_its_cost_is_charged_an_estimate(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    llm.usage.reset(limit=0.01)
    reply = {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
             "usage": {"prompt_tokens": 4000, "completion_tokens": 1000}}
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: JsonResponse(reply))
    assert llm.chat_text("s", "u") == "ok" and llm.chat_text("s", "u") == "ok"
    assert llm.usage.cost > 0.01 and llm.usage.as_dict()["cost_is_partly_estimated"]
    with pytest.raises(llm.BudgetExceeded):     # so the cap still acts
        llm.chat_text("s", "u")


def test_a_cut_text_is_kept_when_its_second_try_fails(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    llm.usage.reset()
    replies = [JsonResponse({"choices": [{"finish_reason": "length", "message": {"content": "most of a report"}}], "usage": {"cost": 0.001}}),
               JsonResponse({}, status=400)]
    replies[1].text = "max_tokens too large"
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: replies.pop(0))
    assert llm.chat_text("s", "u", max_tokens=100) == "most of a report" and llm.usage.last_finish == "length"


def test_a_search_over_mcp_gives_the_same_hits_and_its_cost_counts(monkeypatch):
    from deep_research import web_mcp
    monkeypatch.setattr(llm, "usage", llm.Usage())
    seen = []

    def search(query, page):            # the server's side: what it spends is its own usage
        seen.append(llm.usage.limit)
        llm._charge({"cost": 0.02}, 100, 1)
        llm.usage.searches["api"] = 1
        if query == "down":
            raise ValueError("all backends failed")
        return [{"title": "t", "url": "u", "snippet": "s"}]
    monkeypatch.setattr(tools_module, "search", search)
    monkeypatch.setattr(tools_module, "download", lambda url: ("Title", "text") if url == "good" else (_ for _ in ()).throw(ValueError("is not text")))

    class Server:
        close = None

        def call(self, name, args):     # as if in another process: its counts are not the client's
            mine, llm.usage = llm.usage, llm.Usage()
            try:
                return True, json.dumps(getattr(web_mcp, name[5:])(**args))
            finally:
                llm.usage = mine
    web = web_mcp.Web(Server())
    llm.usage.reset(limit=0.10)
    assert web.search("x") == [{"title": "t", "url": "u", "snippet": "s"}] and web.fetch("good") == ("Title", "text")
    with pytest.raises(ValueError, match="all backends failed"):
        web.search("down", 2)
    with pytest.raises(ValueError, match="is not text"):
        web.fetch("bad")
    assert llm.usage.cost == pytest.approx(0.04) and llm.usage.searches == {"api": 2} and llm.usage.limit == 0.10
    assert seen == [pytest.approx(0.10), pytest.approx(0.08)]          # each is told what is left
    Server.call = lambda self, name, args: (False, "web__search could not be reached")
    with pytest.raises(ValueError, match="could not be reached"):
        web.search("x")


class Dying:
    """A web server's connection whose calls go as told: "closed", "late" or an answer."""
    def __init__(self, *goes):
        self.goes, self.closed, self.lost = list(goes), False, None

    def call(self, name, args):
        go = self.goes.pop(0)
        self.lost = go if go in ("closed", "late") else None
        return (False, "gone.") if self.lost else (True, go)

    def close(self):
        self.closed = True


def test_a_web_server_that_stops_is_started_again_and_then_given_up(monkeypatch):
    from deep_research import web_mcp
    monkeypatch.setattr(llm, "usage", llm.Usage())
    monkeypatch.setattr(tools_module, "WEB", dict(tools_module.WEB, how="mcp"))
    monkeypatch.setattr(tools_module, "download", lambda url: ("Direct", url))
    monkeypatch.setattr(tools_module, "search", lambda query, page: [query])
    page, said = json.dumps({"title": "T", "text": "t"}), []
    servers = [Dying("closed"), Dying(page, "closed"), Dying("closed")]
    first, second, third = servers
    web = web_mcp.Web(start=lambda: servers.pop(0), log=said.append)
    assert web.fetch("u") == ("T", "t") and first.closed and not said and tools_module.WEB["how"] == "mcp"
    assert web.fetch("u") == ("Direct", "u") and second.closed and third.closed        # twice on one request
    assert web.search("q") == ["q"] and len(said) == 1 and tools_module.WEB["how"].startswith("direct, after")
    web.close()

    def none():
        raise RuntimeError("did not start")
    web = web_mcp.Web(Dying("closed"), start=none, log=said.append)
    assert web.fetch("u") == ("Direct", "u") and "did not start" in said[-1]


def test_a_search_whose_answer_is_lost_still_counts_against_the_cap(monkeypatch):
    from deep_research import web_mcp
    monkeypatch.setattr(llm, "usage", llm.Usage())
    monkeypatch.setattr(config, "SEARCH_PROVIDER", "api")
    server = Dying("late")
    web = web_mcp.Web(server, start=lambda: pytest.fail("not asked again: it may still be running"))
    with pytest.raises(ValueError, match="took longer than"):
        web.search("q")
    assert server.closed and llm.usage.cost == config.SEARCH_USD and llm.usage.searches == {"failed": 1} and llm.usage.cost_estimated


def test_web_tools_are_direct_when_asked_for_or_when_there_is_no_server(monkeypatch):
    from deep_research import web_mcp
    said = []
    monkeypatch.setattr(config, "WEB", "direct")
    assert web_mcp.use(said.append) is None and not said
    monkeypatch.setattr(config, "WEB", "mcp")
    monkeypatch.setitem(__import__("sys").modules, "mcp", None)        # as if not installed
    assert web_mcp.use(said.append) is None and "mcp package is not installed" in said[0]
    assert tools_module.WEB["how"] == "direct"
