"""Fixtures of the offline tests."""
import json

import pytest

from deep_research import config, judge, llm
from deep_research.tools import Tools, Workspace
from helpers import fake_search, fake_download, FakePost


@pytest.fixture
def ws(tmp_path):
    return Workspace(tmp_path / "run")


@pytest.fixture
def tools(ws):
    return Tools(ws, search_fn=fake_search, download_fn=fake_download)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    llm.usage.reset()

    def use(*replies):
        post = FakePost(replies)
        monkeypatch.setattr(llm.requests, "post", post)
        return post

    yield use
    llm.usage.reset()


@pytest.fixture
def project(tmp_path, monkeypatch):
    for name, value in (("RUNS", "runs"), ("RESULTS", "results"), ("REFERENCES", "references"),
                        ("QUERIES", "queries.jsonl")):
        monkeypatch.setattr(config, name, tmp_path / value)
    rows = [{"id": f"q{i:02d}", "use_case": "u", "question": f"Question {i}?"} for i in (1, 2, 3)]
    config.QUERIES.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(llm.usage, "limit", None)
    monkeypatch.setattr(judge, "question_parts", lambda question: ["part one", "part two"])
    return tmp_path
