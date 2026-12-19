"""What several test files use: scripted models, fake pages, small reports."""
import json

from deep_research import config, evals, judge
from deep_research.agent import Agent
from deep_research.tools import Workspace


PAGE = "\n".join(f"Line {i}: the widget costs {i} dollars." for i in range(1, 801))


def fake_search(query, page=1):
    return [{"title": f"Result {page}", "url": f"https://example.com/{page}", "snippet": "a snippet"}]


def fake_download(url):
    if "bad" in url:
        raise ValueError("could not be fetched (Timeout)")
    return "Widget prices", PAGE


def scripted(replies):
    """A chat_json that returns the given replies in turn, then 'finish'."""
    queue = list(replies)

    def chat_json(system, user, model=None, **kw):
        chat_json.prompts.append(user)
        if "plan research" in system:
            return {"steps": [{"title": "Find prices", "detail": "look them up"}]}
        item = queue.pop(0) if queue else {"action": "finish", "input": {}}
        if isinstance(item, Exception):
            raise item
        return item

    chat_json.prompts = []
    return chat_json


def make_agent(ws, tools, replies, chat_text=None, **kw):
    return Agent("What do widgets cost?", ws, tools=tools, chat_json=scripted(replies),
                 chat_text=chat_text or (lambda system, user, **k: "Widgets cost 5 dollars [1]."),
                 log=lambda *_: None, **kw)


class FakePost:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def __call__(self, url, **kw):
        self.calls += 1
        status, payload = self.replies.pop(0)
        return type("R", (), {"status_code": status, "text": json.dumps(payload), "headers": {},
                              "json": lambda self: payload})()


def reply(text, cost=0.01):
    return 200, {"choices": [{"message": {"content": text}}],
                 "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": cost}}


def fake_scores(score=4):
    return {c: {"score": score, "why": ""} for c in judge.CRITERIA}


def write_reports(reference_for=()):
    for q in evals.load_queries():
        ws = Workspace(config.RUNS / q["id"])
        (ws.path / "report.md").write_text("A claim that has enough words to be checked [1].")
    for qid in reference_for:
        (config.REFERENCES / qid).mkdir(parents=True)
        (config.REFERENCES / qid / "gemini.md").write_text("reference report")


def tool_reply(name, arguments):
    return 200, {"choices": [{"message": {"content": None, "tool_calls": [
        {"function": {"name": name, "arguments": arguments}}]}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.01}}


class JsonResponse:
    def __init__(self, data, status=200):
        self.status_code, self._data, self.text = status, data, ""

    def json(self):
        return self._data
