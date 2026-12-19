"""The client of the model's API: retries, costs, caps and replies that run out of room. No network."""
import json

import pytest

from deep_research import config, llm, tools as tools_module
from helpers import make_agent, reply, tool_reply, JsonResponse


# -- the model client ------------------------------------------------------
def test_cost_is_added_up_and_the_cap_stops_the_next_call(client):
    post = client(reply("one", 0.06), reply("two", 0.06), reply("three"))
    llm.usage.reset(limit=0.10)
    assert llm.chat([{"role": "user", "content": "x"}]) == "one"
    assert llm.chat([{"role": "user", "content": "x"}]) == "two"
    with pytest.raises(llm.BudgetExceeded):
        llm.chat([{"role": "user", "content": "x"}])
    assert post.calls == 2 and llm.usage.cost == pytest.approx(0.12)


def test_rate_limits_and_server_errors_are_retried(client):
    post = client((429, {"error": "slow down"}), (503, {}), reply("ok"))
    assert llm.chat([{"role": "user", "content": "x"}]) == "ok"
    assert post.calls == 3 and llm.usage.calls == 1


def test_a_request_the_service_rejects_is_not_retried(client):
    post = client((400, {"error": "bad request"}), reply("never reached"))
    with pytest.raises(RuntimeError, match="HTTP 400"):
        llm.chat([{"role": "user", "content": "x"}])
    assert post.calls == 1 and llm.usage.calls == 0


def test_retries_give_up_and_say_why(client):
    post = client(*[(503, {})] * 20)
    with pytest.raises(RuntimeError, match="HTTP 503"):
        llm.chat([{"role": "user", "content": "x"}])
    assert post.calls == 7
    post = client((200, {"error": {"message": "provider overloaded"}}), reply("ok"))   # an error inside a 200 reply
    assert llm.chat([{"role": "user", "content": "x"}]) == "ok" and post.calls == 2


def test_empty_replies_are_retried_a_few_times_then_reported_with_the_reason(client):
    post = client(reply(""), reply(""), reply("third time"))
    assert llm.chat([{"role": "user", "content": "x"}]) == "third time"
    assert post.calls == 3 and llm.usage.empty_replies == 2
    post = client(*[reply("")] * 6)
    with pytest.raises(RuntimeError, match="empty reply .finish_reason="):
        llm.chat([{"role": "user", "content": "x"}])
    assert post.calls == 4  # each one is billed, so it stops


def test_a_text_cut_at_the_output_limit_is_asked_for_again_with_more_room(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    llm.usage.reset()
    asked = []
    def post(url, headers=None, json=None, timeout=None):
        asked.append(json["max_tokens"])
        cut = len(asked) == 1
        return JsonResponse({"choices": [{"finish_reason": "length" if cut else "stop",
                                          "message": {"content": "half a rep" if cut else "the whole report"}}],
                             "usage": {"cost": 0.001}})
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.chat_text("s", "u", max_tokens=100) == "the whole report"
    assert asked == [100, 200] and llm.usage.last_finish == "stop"


# -- replies that run out of room ------------------------------------------
def limits_asked(monkeypatch, replies):
    """Answer with (finish_reason, text) in turn; returns the list of output limits asked for."""
    asked, queue = [], list(replies)

    def post(url, json=None, **kw):
        asked.append(json["max_tokens"])
        finish, text = queue.pop(0)
        payload = {"choices": [{"finish_reason": finish, "message": {"content": text}}], "usage": {"cost": 0.001}}
        return type("R", (), {"status_code": 200, "text": "", "headers": {}, "json": lambda self: payload})()

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm, "usage", llm.Usage())
    monkeypatch.setattr(llm.requests, "post", post)
    return asked


def test_a_reply_that_reasoned_its_room_away_is_asked_for_with_twice_the_room(monkeypatch):
    asked = limits_asked(monkeypatch, [("length", ""), ("stop", "the summary")])
    assert llm.chat_text("s", "u", max_tokens=600) == "the summary"
    assert asked == [600, 1200] and llm.usage.empty_replies == 1


def test_a_reply_empty_for_want_of_room_twice_is_not_asked_for_again(monkeypatch):
    asked = limits_asked(monkeypatch, [("length", "")] * 6)
    with pytest.raises(RuntimeError, match="finish_reason=length"):
        llm.chat_text("s", "u", max_tokens=600)
    assert asked == [600, 1200]  # each one is billed


def test_an_empty_reply_for_another_reason_keeps_its_limit(monkeypatch):
    asked = limits_asked(monkeypatch, [("stop", ""), ("stop", ""), ("stop", "there")])
    assert llm.chat_text("s", "u", max_tokens=600) == "there" and asked == [600, 600, 600]


def test_a_summary_of_old_steps_has_room_for_the_models_reasoning(monkeypatch):
    from deep_research.memory import llm_summarizer
    asked = limits_asked(monkeypatch, [("stop", "a summary")])
    assert llm_summarizer(llm.chat_text)("steps") == "a summary"
    assert asked == [config.SUMMARY_TOKENS] and config.SUMMARY_TOKENS >= config.READER_TOKENS


def test_the_end_of_the_models_own_thinking_is_kept_as_the_reason(client):
    def thought(text, args="{}"):
        status, payload = tool_reply("finish", args)
        payload["choices"][0]["message"]["reasoning"] = text
        return status, payload
    client(thought("Enough is known.\n\nFinish."))
    assert llm.chat_action("s", "u", tools_module.SCHEMAS)["reason"] == "Enough is known. Finish."
    client(thought("first thoughts " * 200 + "so I will finish"))
    reason = llm.chat_action("s", "u", tools_module.SCHEMAS)["reason"]
    assert reason.startswith("...") and reason.endswith("so I will finish") and len(reason) < 420
    assert not any("reason" in t["parameters"]["properties"] for t in tools_module.SCHEMAS)


def test_the_room_is_doubled_once_however_the_reply_ran_out(monkeypatch):
    for replies in ([("length", ""), ("length", "cut")], [("length", "cut"), ("length", "")], [("length", "cut"), ("length", "more")]):
        asked = limits_asked(monkeypatch, replies + [("stop", "not asked for")])
        assert llm.chat_text("s", "u", max_tokens=600) in ("cut", "more")
        assert asked == [600, 1200] and llm.usage.last_finish == "length"


def test_a_reply_with_several_calls_runs_one_and_says_so(client, ws, tools):
    status, payload = tool_reply("web_search", '{"query": "a"}')
    payload["choices"][0]["message"]["tool_calls"] *= 3
    client((status, payload))
    out = llm.chat_action("s", "u", tools_module.SCHEMAS)
    assert out["dropped"] == 2
    agent = make_agent(ws, tools, [out])
    agent.run()
    assert "called 3 tools at once. Only this one was run" in agent.memory.steps[0].observation
