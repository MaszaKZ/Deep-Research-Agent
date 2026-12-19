"""Chat calls to OpenRouter with plain HTTP, and a running total of what they cost."""
import json
import os
import re
import threading
import time

import requests

from . import config

URL = "https://openrouter.ai/api/v1/chat/completions"


class BudgetExceeded(RuntimeError):
    pass


class OutOfRoom(RuntimeError):
    """The model's reasoning used up the output limit, twice, before it wrote anything."""


class Usage:
    """Calls, tokens and dollars since the last reset. `limit` stops further calls."""

    def __init__(self):
        # How the latest reply ended belongs to the thread that asked: the report check asks
        # several at once (check.py), and one must not read another's.
        self._mine, self.lock = threading.local(), threading.Lock()
        self.reset()

    last_finish = property(lambda self: getattr(self._mine, "finish", None),   # why it ended; "length": cut at the limit
                           lambda self, value: setattr(self._mine, "finish", value))
    last_limit = property(lambda self: getattr(self._mine, "limit", 0),        # the output limit it was given
                          lambda self, value: setattr(self._mine, "limit", value))

    def reset(self, limit=None):
        self.calls = self.prompt_tokens = self.completion_tokens = 0
        self.cached_tokens = 0   # of the prompt tokens, those the provider says it read from its cache
        self.cost = 0.0
        self.empty_replies = 0
        self.last_empty = None
        self.searches = {}   # how each web search was answered: "api", "scraped", "none", "failed"
        self.last_finish, self.last_limit = None, 0
        self.cost_estimated = False   # some reply did not say what it cost, so cost_usd includes an estimate
        self.search_error = None      # why the search API last failed, if it did
        self.limit = limit

    def as_dict(self):
        return {"calls": self.calls, "prompt_tokens": self.prompt_tokens, "cached_tokens": self.cached_tokens,
                "completion_tokens": self.completion_tokens, "empty_replies": self.empty_replies,
                "last_empty_reply": self.last_empty, "searches": dict(self.searches),
                "search_api_error": self.search_error, "cost_is_partly_estimated": self.cost_estimated,
                "cost_usd": round(self.cost, 4)}


usage = Usage()


def _charge(u, tokens_in, tokens_out, floor=0.0):
    """Add a reply's cost to the running total. If the reply does not say what it cost, charge
    an estimate rather than nothing: a cap that counts nothing never acts."""
    cost = u.get("cost")
    if cost is None:
        cost = floor + tokens_in * config.FALLBACK_USD_IN + tokens_out * config.FALLBACK_USD_OUT
        usage.cost_estimated = True
    with usage.lock:
        usage.calls += 1
        usage.prompt_tokens += tokens_in
        usage.cached_tokens += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        usage.completion_tokens += tokens_out
        usage.cost += cost


def _message(body, grow=True):
    """Send one request and return the reply's message: text, a tool call, or both.
    Raises BudgetExceeded once the run's cap is reached. With `grow`, a reply that ran out of
    room before it wrote anything is asked for once more with twice the room."""
    if usage.limit is not None and usage.cost >= usage.limit:
        raise BudgetExceeded(f"spending cap of ${usage.limit:.2f} reached")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")
    body = dict(body, usage={"include": True})
    error, empties = "no reply", 0
    for attempt in range(7):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
        except requests.RequestException as e:
            error = str(e)
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 429:  # a per-minute limit: wait it out rather than give up
            error = f"HTTP 429: {r.text[:200]}"
            wait = r.headers.get("retry-after", "")
            time.sleep(min(60, float(wait)) if wait.replace(".", "", 1).isdigit() else 15 * (attempt + 1))
            continue
        if r.status_code in (408, 500, 502, 503, 504):
            error = f"HTTP {r.status_code}: {r.text[:200]}"
            time.sleep(2 ** attempt)
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"OpenRouter HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        if data.get("error"):
            error = str(data["error"])[:300]
            time.sleep(2 ** attempt)
            continue
        u = data.get("usage") or {}
        _charge(u, u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0)
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        if (message.get("content") or "").strip() or message.get("tool_calls"):
            usage.last_finish, usage.last_limit = choice.get("finish_reason"), body.get("max_tokens") or 0
            return message
        # Say why it was empty. Seen so far: native=MALFORMED_FUNCTION_CALL, when a prompt
        # describes tools in words and the model tries to call them without their being
        # declared (chat_action declares them, which is the cure).
        error = (f"empty reply (finish_reason={choice.get('finish_reason')}, "
                 f"native={choice.get('native_finish_reason')}, "
                 f"reasoning_tokens={(u.get('completion_tokens_details') or {}).get('reasoning_tokens')}, "
                 f"completion_tokens={u.get('completion_tokens')}, refusal={message.get('refusal')})")
        usage.empty_replies += 1
        usage.last_empty = error
        empties += 1
        if choice.get("finish_reason") == "length":
            # The same limit would fail the same way, so it is doubled, once.
            if not grow:
                usage.last_finish = "length"
                raise OutOfRoom(f"OpenRouter call failed: {error}")
            grow = False
            body["max_tokens"] *= 2
            continue
        if empties == 4:  # each empty reply is billed, so there is a limit
            break
        time.sleep(3 * empties)  # they come in bursts; a pause usually clears them
    raise RuntimeError(f"OpenRouter call failed: {error}")


def chat(messages, model=None, json_mode=False, temperature=0.2, max_tokens=4000, grow=True, effort=None):
    """Return the reply text. `grow`: see _message. `effort`: how long the model may reason, if it does."""
    body = {"model": model or config.AGENT_MODEL, "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if effort:
        body["reasoning"] = {"effort": effort}
    return _message(body, grow).get("content") or ""


def _cut_at(limit):
    """Was the latest reply cut off, with no more room than `limit`? If it was already given
    twice the room, asking again would only repeat that call."""
    return usage.last_finish == "length" and usage.last_limit <= limit


def chat_action(system, user, tools, model=None, temperature=0.2, max_tokens=8000):
    """Have the model choose one of `tools` ([{name, description, parameters}]) and return
    {"action", "input", "reason", "notes"}. The tools are declared to the API, so the
    model answers with a tool call rather than with JSON written out as text. Every tool may
    carry "notes" among its arguments, which are lifted out of the input. "reason" is the end of
    the model's own thinking, where it decides; the model is not asked to write one as well.
    One call is taken from a reply; "dropped" says how many more there were."""
    body = {"model": model or config.AGENT_MODEL, "temperature": temperature, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "tools": [{"type": "function", "function": t} for t in tools], "tool_choice": "required"}
    message = _message(body)
    calls = message.get("tool_calls") or []
    if not calls:  # a model that wrote the action out as text instead
        reply = parse_json(message.get("content") or "")
        reply.setdefault("input", {})
        return reply
    function = calls[0].get("function") or {}
    args = function.get("arguments")
    args = parse_json(args) if isinstance(args, str) and args.strip() else (args if isinstance(args, dict) else {})
    out = {"action": str(function.get("name", "")), "reason": args.pop("reason", "") or _decision(message),
           "notes": args.pop("notes", []), "input": args}
    return {**out, "dropped": len(calls) - 1} if len(calls) > 1 else out


def _decision(message, limit=400):
    """The last part of the thinking a reply came with; "" if the provider does not return it."""
    text = " ".join(str(message.get("reasoning") or "").split())
    return text if len(text) <= limit else "..." + text[-limit:].split(" ", 1)[-1]


def parse_json(text):
    """The first JSON object in a reply, whether bare, fenced, or wrapped in prose."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in reply")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise ValueError("reply is not a JSON object")
    return obj


def chat_json(system, user, model=None, temperature=0.2, max_tokens=4000, effort=None):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    text = chat(messages, model=model, json_mode=True, temperature=temperature, max_tokens=max_tokens, effort=effort)
    if _cut_at(max_tokens):   # not whole JSON: once more with twice the room
        text = chat(messages, model=model, json_mode=True, temperature=temperature, max_tokens=max_tokens * 2, grow=False,
                    effort=effort)
    return parse_json(text)


def chat_text(system, user, model=None, temperature=0.2, max_tokens=6000, effort=None):
    """The reply as text. A reply cut off at the output limit (which a model's own reasoning
    also counts against) is asked for once more with twice the room. If it is cut again the
    cut text is returned, and usage.last_finish stays "length" for the caller to act on."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    text = chat(messages, model=model, temperature=temperature, max_tokens=max_tokens, effort=effort)
    if _cut_at(max_tokens):
        try:
            text = chat(messages, model=model, temperature=temperature, max_tokens=max_tokens * 2, grow=False,
                        effort=effort)
        except BudgetExceeded:
            raise
        except RuntimeError:        # the second try failed: the cut text is still better than nothing
            usage.last_finish = "length"
    return text


def _excerpt(content, query, size=300):
    """The part of a result's text that shares most with the query, as its snippet. The text is
    the search engine's own excerpt of the page, so the snippet is the engine's words."""
    text = " ".join(re.sub(r"[#*_`>|]+", " ", str(content or "")).split())
    if len(text) <= size:
        return text
    terms = {t for t in re.findall(r"[a-z0-9][\w.%-]*", query.lower()) if len(t) >= 4 or t[:1].isdigit()}
    best, best_score = 0, -1
    for start in range(0, len(text) - size // 2, size // 3):
        window = text[start: start + size].lower()
        score = sum(1 for t in terms if t in window)
        if score > best_score:
            best, best_score = start, score
    cut = text[best: best + size]
    if best:                                   # begin at a word, not in the middle of one
        cut = cut[cut.find(" ") + 1:]
    return ("..." if best else "") + cut.rsplit(" ", 1)[0] + "..."


def web_search(query, max_results):
    """One web search through OpenRouter's web plugin: [{url, title, snippet}].

    The plugin runs the search with the engine set in config and returns every result as
    structured data beside the model's reply: its link, its title and the engine's excerpt of
    the page. Those are used as they come. The model's own reply is not needed and is cut to a
    few tokens, so no model stands between the search engine and the agent. Raises
    RuntimeError if the request fails."""
    if usage.limit is not None and usage.cost >= usage.limit:
        raise BudgetExceeded(f"spending cap of ${usage.limit:.2f} reached")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")
    body = {"model": config.SEARCH_MODEL, "messages": [{"role": "user", "content": query}],
            "max_tokens": 16, "reasoning": {"effort": "none"}, "usage": {"include": True},
            "plugins": [{"id": "web", "engine": config.SEARCH_ENGINE, "mode": config.SEARCH_MODE,
                         "max_results": max_results}]}
    try:
        r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=60)
    except requests.RequestException as e:
        raise RuntimeError(f"search request failed: {e}")
    if r.status_code >= 400:
        raise RuntimeError(f"search HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    if data.get("error"):
        raise RuntimeError(f"search failed: {str(data['error'])[:200]}")
    u = data.get("usage") or {}
    _charge(u, u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0, floor=config.SEARCH_USD)
    message = ((data.get("choices") or [{}])[0].get("message") or {})
    def same(url):   # one page, however its address is written
        url = re.sub(r"^https?://(www\.)?", "", url.split("#")[0]).rstrip("/")
        return re.sub(r"[?&]utm_[^&]*", "", url).rstrip("?").lower()
    hits, seen = [], set()
    for a in message.get("annotations") or []:
        c = a.get("url_citation") if isinstance(a, dict) and isinstance(a.get("url_citation"), dict) else a
        url = str((c or {}).get("url", "")) if isinstance(c, dict) else ""
        if not url.startswith("http") or same(url) in seen:
            continue
        seen.add(same(url))
        hits.append({"url": url, "title": " ".join(str(c.get("title") or url).split()),
                     "snippet": _excerpt(c.get("content"), query)})
    return hits
