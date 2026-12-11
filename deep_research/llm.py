"""Chat calls to OpenRouter with plain HTTP, and a running total of what they cost."""
import json
import os
import re
import time

import requests

from . import config

URL = "https://openrouter.ai/api/v1/chat/completions"


class BudgetExceeded(RuntimeError):
    pass


class Usage:
    """Calls, tokens and dollars since the last reset. `limit` stops further calls."""

    def __init__(self):
        self.reset()

    def reset(self, limit=None):
        self.calls = self.prompt_tokens = self.completion_tokens = 0
        self.cost = 0.0
        self.empty_replies = 0
        self.last_empty = None
        self.limit = limit

    def as_dict(self):
        return {"calls": self.calls, "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens, "empty_replies": self.empty_replies,
                "last_empty_reply": self.last_empty,
                "cost_usd": round(self.cost, 4)}


usage = Usage()


def _message(body):
    """Send one request and return the reply's message: text, a tool call, or both.
    Raises BudgetExceeded once the run's cap is reached."""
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
        usage.calls += 1
        usage.prompt_tokens += u.get("prompt_tokens") or 0
        usage.completion_tokens += u.get("completion_tokens") or 0
        usage.cost += u.get("cost") or 0.0
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        if (message.get("content") or "").strip() or message.get("tool_calls"):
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
        if empties == 4:  # each empty reply is billed, so there is a limit
            break
        time.sleep(3 * empties)  # they come in bursts; a pause usually clears them
    raise RuntimeError(f"OpenRouter call failed: {error}")


def chat(messages, model=None, json_mode=False, temperature=0.2, max_tokens=4000):
    """Return the reply text."""
    body = {"model": model or config.AGENT_MODEL, "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    return _message(body).get("content") or ""


def chat_action(system, user, tools, model=None, temperature=0.2, max_tokens=4000):
    """Have the model choose one of `tools` ([{name, description, parameters}]) and return
    {"action", "input", "reason", "notes"}. The tools are declared to the API, so the
    model answers with a tool call rather than with JSON written out as text. Every tool
    may carry "reason" and "notes" among its arguments; they are lifted out of the input."""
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
    return {"action": str(function.get("name", "")), "reason": args.pop("reason", ""),
            "notes": args.pop("notes", []), "input": args}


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


def chat_json(system, user, model=None, temperature=0.2, max_tokens=4000):
    text = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                model=model, json_mode=True, temperature=temperature, max_tokens=max_tokens)
    return parse_json(text)


def chat_text(system, user, model=None, temperature=0.2, max_tokens=6000):
    return chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                model=model, temperature=temperature, max_tokens=max_tokens)
