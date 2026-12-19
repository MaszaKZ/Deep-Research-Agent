"""The loop, its memory, the reader, and how a prompt is put together. Scripted model replies, no network."""
import json

import pytest

from deep_research import config, evals, judge, llm, tools as tools_module
from deep_research.agent import Agent
from deep_research.memory import Memory
from deep_research.tools import Tools, Workspace
from helpers import (PAGE, fake_search, fake_download, scripted, make_agent, reply, fake_scores, write_reports, tool_reply)


def search_step(i):
    return {"reason": "", "action": "web_search", "input": {"query": f"q{i}"}}


# -- the loop --------------------------------------------------------------
def test_loop_runs_actions_then_finishes_and_writes(ws, tools):
    agent = make_agent(ws, tools, [
        {"reason": "look", "notes": [], "action": "web_search", "input": {"query": "widget price"}},
        {"reason": "read", "notes": [], "action": "web_fetch", "input": {"url": "https://example.com/1"}},
        {"reason": "done", "notes": ["Widgets cost 5 dollars [1]"], "action": "finish", "input": {}},
    ])
    report = agent.run()
    assert agent.stopped == "finished" and len(agent.memory.steps) == 2
    assert agent.memory.notes == ["Widgets cost 5 dollars [1]"]
    assert report.endswith("[1] Widget prices. https://example.com/1")
    assert (ws.path / "report.md").exists() and (ws.path / "steps" / "002.json").exists()
    assert "a snippet" in agent.chat_json.prompts[2]  # the search result reached the next prompt


def test_loop_stops_at_the_step_cap(ws, tools):
    agent = make_agent(ws, tools, [search_step(i) for i in range(50)], max_steps=4)
    agent.run()
    assert agent.stopped == "step cap" and len(agent.memory.steps) == 4


def test_loop_stops_at_the_spending_cap_and_still_writes(ws, tools):
    agent = make_agent(ws, tools, [search_step(1), llm.BudgetExceeded("cap")])
    assert "Widgets cost" in agent.run()
    assert agent.stopped == "spending cap" and len(agent.memory.steps) == 1


def test_a_failed_model_call_ends_the_loop_but_not_the_run(ws, tools):
    agent = make_agent(ws, tools, [search_step(1), RuntimeError("OpenRouter call failed: HTTP 429")])
    assert "Widgets cost" in agent.run()
    assert agent.stopped.startswith("model error") and len(agent.memory.steps) == 1


def test_bad_json_and_repeats_are_told_to_the_model(ws, tools):
    agent = make_agent(ws, tools, [ValueError("no JSON object in reply"), search_step(1), search_step(1)])
    agent.run()
    obs = [s.observation for s in agent.memory.steps]
    assert "could not be read as JSON" in obs[0]
    assert "Results for" in obs[1]
    assert "already did exactly this at step 2" in obs[2]


@pytest.mark.parametrize("notes", [5, {"a": 1}, None, [1, None, ["x"]]])
def test_notes_of_the_wrong_type_are_ignored(ws, tools, notes):
    agent = make_agent(ws, tools, [dict(search_step(1), notes=notes)])
    agent.run()
    assert agent.memory.notes == [] and len(agent.memory.steps) == 1


def test_a_note_given_as_one_string_is_one_note(ws, tools):
    agent = make_agent(ws, tools, [dict(search_step(1), notes="fact one")])
    agent.run()
    assert agent.memory.notes == ["fact one"]


def test_a_note_citing_something_never_fetched_is_refused_and_reported(ws, tools):
    agent = make_agent(ws, tools, [
        {"reason": "", "action": "web_fetch", "input": {"url": "https://example.com/1"}},
        dict(search_step(1), notes=["Real fact [1]", "From a snippet [7]"]),
    ])
    agent.run()
    assert agent.memory.notes == ["Real fact [1]"]
    told = agent.memory.steps[1].observation
    assert "1 of your notes was not saved" in told and "From a snippet" not in told   # not echoed into the history


def test_a_reply_with_half_a_surrogate_pair_is_logged_not_fatal(ws, tools):
    agent = make_agent(ws, tools, [dict(search_step(1), reason="odd \ud83d char", notes=["n \ud83d"])])
    agent.run()
    assert len(agent.memory.steps) == 1 and (ws.path / "steps" / "001.json").exists()


def test_report_is_written_when_the_cap_is_hit_with_a_summary_due(ws, tools):
    """The call that crosses the cap produces step 11, so the next render owes a
    summary of steps 1-5. The summariser is over budget; the report must still appear."""
    over = {"budget": False}

    def chat_text(system, user, **k):
        if "Condense" in system and over["budget"]:
            raise llm.BudgetExceeded("cap")
        return "Widgets cost 5 dollars."

    agent = make_agent(ws, tools, [search_step(i) for i in range(11)] + [llm.BudgetExceeded("cap")],
                       chat_text=chat_text)
    plan = agent.make_plan()
    agent.work(plan)
    over["budget"] = True
    report = agent.write(plan)
    assert agent.stopped == "spending cap"
    assert report.startswith("Widgets cost") and (ws.path / "report.md").exists()


def test_a_writer_that_thinks_until_its_room_is_gone_is_asked_to_think_less(ws, tools):
    efforts = []

    def chat_text(system, user, **kw):
        efforts.append(kw.get("effort"))
        if len(efforts) == 1:
            raise llm.OutOfRoom("all thinking")
        return "Widgets cost 5 dollars."
    agent = make_agent(ws, tools, [], chat_text=chat_text)
    assert agent.write([]).startswith("Widgets cost 5 dollars.") and efforts == [None, "low"] and not agent.write_error


def test_report_falls_back_to_the_notes_when_the_model_cannot_write(ws, tools):
    def chat_text(system, user, **k):
        raise RuntimeError("OpenRouter call failed")

    agent = make_agent(ws, tools, [
        {"reason": "", "action": "web_fetch", "input": {"url": "https://example.com/1"}},
        {"reason": "", "notes": ["Widgets cost 5 dollars [1]"], "action": "finish", "input": {}},
    ], chat_text=chat_text)
    report = agent.run()
    assert agent.write_error.startswith("RuntimeError")
    assert "- Widgets cost 5 dollars [1]" in report and "## Sources" in report
    assert (ws.path / "report.md").read_text(encoding="utf-8") == report


def test_a_fresh_workspace_forgets_the_previous_run(tmp_path):
    first = Workspace(tmp_path / "q01")
    first.add_source("https://old.example", "Old", "old text")
    (first.path / "steps" / "001.json").write_text("{}")
    again = Workspace(tmp_path / "q01", fresh=True)
    assert again.sources == [] and not list((again.path / "steps").iterdir())
    assert Workspace(tmp_path / "q01").sources == []  # and reopening without fresh keeps what is there


# -- memory ----------------------------------------------------------------
def test_old_steps_are_summarised_in_order_and_only_once(ws):
    calls = []

    def summarize(text):
        calls.append(text)
        return f"summary {len(calls)}"

    m = Memory(ws, summarize, keep_recent=3, chunk=2)
    for i in range(1, 8):
        m.add("r", "web_search", {"query": f"q{i}"}, f"result {i}")
    text = m.render()
    # 7 steps, keep 3 -> 4 old -> two groups of 2 summarised, steps 5-7 word for word
    assert text.index("Steps 1-2 (summary): summary 1") < text.index("Steps 3-4 (summary): summary 2")
    assert "result 4" not in text and all(f"result {i}" in text for i in (5, 6, 7))
    m.render()
    assert len(calls) == 2  # rendering again does not summarise again
    m.add("r", "web_search", {"query": "q8"}, "result 8")
    assert "result 5" in m.render() and len(calls) == 2  # step 5 waits until its group is full
    assert json.loads((ws.path / "steps" / "001.json").read_text())["observation"] == "result 1"


def test_notes_survive_and_do_not_repeat(ws):
    m = Memory(ws, lambda t: "s")
    ws.add_source("u1", "A", "text")
    ws.add_source("u2", "B", "text")
    m.note(["a [1]", "a [1]", "", None, "b [2]"])
    assert m.notes == ["a [1]", "b [2]"]
    assert (ws.path / "scratchpad.md").read_text() == "- a [1]\n- b [2]"


# -- the reader and the review before finishing ----------------------------
def test_a_fetch_returns_the_readers_digest_and_keeps_the_whole_page(ws):
    read = []

    def reader(title, text):
        read.append(len(text))
        return "Vendor blog, 2026. Widgets cost 777 dollars."

    t = Tools(ws, download_fn=fake_download, reader=reader)
    out = t.call("web_fetch", {"url": "https://example.com/a"})
    assert "Digest of the document" in out and "Widgets cost 777 dollars." in out and "Line 1:" not in out
    assert read == [len(PAGE)]                                  # the reader saw the whole page
    assert "Line 777:" in t.call("find_in_page", {"source": 1, "keyword": "777 dollars"})
    raw = t.call("web_fetch", {"url": "https://example.com/a", "page": 1})
    assert "Line 1:" in raw and "Digest" not in raw            # a page number asks for the raw text
    t.call("web_fetch", {"url": "https://example.com/a"})
    assert len(read) == 1                                       # the digest is made once


def test_a_fetch_falls_back_to_the_raw_page_when_the_reader_fails(ws):
    def reader(title, text):
        raise RuntimeError("OpenRouter call failed")

    out = Tools(ws, download_fn=fake_download, reader=reader).call("web_fetch", {"url": "https://example.com/a"})
    assert "Page 1 of" in out and "Line 1:" in out


def test_the_agent_tells_its_reader_the_question_and_why_it_opened_the_page(ws):
    seen = {}

    def chat_text(system, user, **k):
        if "read one web page" in system:
            seen["user"] = user
            return "A digest."
        return "Report."

    agent = Agent("What do widgets cost?", ws, chat_json=scripted([
        {"reason": "the price list should have it", "action": "web_fetch", "input": {"url": "https://example.com/a"}}]),
        chat_text=chat_text, log=lambda *_: None)
    agent.tools._download = fake_download
    agent.run()
    assert "What do widgets cost?" in seen["user"] and "the price list should have it" in seen["user"]
    assert "A digest." in agent.memory.steps[0].observation


def test_a_review_that_cannot_be_asked_does_not_block_finishing(ws, tools):
    def chat(system, user, model=None, **kw):
        if "review a research agent" in system:
            raise RuntimeError("OpenRouter call failed")
        return {"steps": []} if "plan research" in system else {"action": "finish", "input": {}}

    agent = Agent("q", ws, tools=tools, chat_json=chat, chat_text=lambda *a, **k: "Report.", log=lambda *_: None)
    agent.run()
    assert agent.stopped == "finished" and agent.memory.steps == []


def test_judging_only_the_agent_keeps_the_reference_scores(project, monkeypatch):
    write_reports(reference_for=["q02"])
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8: {"checked": 2, "points": 2.0, "supported": 1.0})
    monkeypatch.setattr(judge, "coverage_against", lambda q, cand, ref: {"points": 4, "covered": 0.5})
    monkeypatch.setattr(judge, "rubric", lambda q, report, parts=None: fake_scores(3))
    evals.judge_queries(evals.load_queries(), log=lambda *_: None)
    monkeypatch.setattr(judge, "rubric", lambda q, report, parts=None: fake_scores(5))
    evals.judge_queries(evals.load_queries(), only=["agent"], log=lambda *_: None)
    saved = {(r["id"], r["system"]): r["rubric"]["coverage"]["score"]
             for r in evals._jsonl(config.RESULTS / "scores.jsonl")}
    assert saved == {("q01", "agent"): 5, ("q02", "agent"): 5, ("q03", "agent"): 5, ("q02", "gemini"): 3}


# -- declared tool calls ---------------------------------------------------
def test_chat_action_declares_the_tools_and_reads_the_call(client, monkeypatch):
    post = client(tool_reply("web_search", json.dumps(
        {"reason": "to look", "notes": ["a fact [1]"], "query": "widgets", "page": 2})))
    sent = {}
    monkeypatch.setattr(llm.requests, "post", lambda url, **kw: sent.update(kw["json"]) or post(url, **kw))
    out = llm.chat_action("sys", "user", tools_module.SCHEMAS)
    assert out == {"action": "web_search", "reason": "to look", "notes": ["a fact [1]"],
                   "input": {"query": "widgets", "page": 2}}
    assert [t["function"]["name"] for t in sent["tools"]] == ["web_search", "web_fetch", "find_in_page", "finish"]
    assert sent["tool_choice"] == "required" and "response_format" not in sent


def test_chat_action_copes_with_no_arguments_and_with_an_action_written_as_text(client):
    client(tool_reply("finish", ""))
    assert llm.chat_action("s", "u", tools_module.SCHEMAS) == {"action": "finish", "reason": "", "notes": [], "input": {}}
    client(reply('{"action": "finish", "reason": "done"}'))
    assert llm.chat_action("s", "u", tools_module.SCHEMAS)["action"] == "finish"
    client(tool_reply("web_search", "{not json"))
    with pytest.raises(ValueError):
        llm.chat_action("s", "u", tools_module.SCHEMAS)


def test_every_tool_the_program_runs_is_declared_with_the_inputs_it_takes():
    declared = {t["name"]: set(t["parameters"]["properties"]) - {"notes"} for t in tools_module.SCHEMAS}
    assert declared == {"web_search": {"query", "page"}, "web_fetch": {"urls", "page", "looking_for"},
                        "find_in_page": {"source", "keyword"}, "finish": set()}


def test_a_report_still_cut_after_the_retry_says_so(ws, tools):
    def chat_text(system, user, **kw):
        llm.usage.last_finish = "length"
        return "A report that stops in the mid"
    agent = make_agent(ws, tools, [], chat_text=chat_text)
    report = agent.run()
    assert agent.report_cut and "This report is incomplete" in report
    # A "length" left over from an earlier call (a digest, say) must not mark a whole report as cut.
    llm.usage.last_finish = "length"
    other = make_agent(Workspace(ws.path.parent / "other"), tools, [])
    whole = other.run()
    assert not other.report_cut and "This report is incomplete" not in whole
    llm.usage.last_finish = None


def test_the_same_note_is_kept_once_and_task_notes_may_hold_brackets(ws):
    memory = Memory(ws, lambda text: "summary")
    assert memory.note(["Total is 42", "total  is 42", "rows [10, 20]"]) == ["rows [10, 20]"]
    assert memory.notes == ["Total is 42"]
    assert memory.note(["rows [10, 20]"], strict=False) == [] and memory.notes[-1] == "rows [10, 20]"


def test_the_reader_sees_the_relevant_part_of_a_long_document_not_just_its_start(ws, tools, monkeypatch):
    from deep_research.agent import reader_view
    monkeypatch.setattr(config, "READER_CHARS", 4000)
    text = "opening words. " * 300 + "filler text here. " * 3000 + "Widget tariffs rose to 17 percent in Ruritania. " + "tail. " * 3000
    view = reader_view(text, "What tariffs apply to widgets in Ruritania?")
    assert view.startswith("opening words.") and "17 percent in Ruritania" in view and len(view) < 4200
    assert reader_view("short text", "q") == "short text"


def test_a_longer_page_may_have_a_longer_digest(ws, monkeypatch):
    from deep_research.agent import digest_words
    assert [digest_words("x" * n) for n in (500, 11_000, 20_000, 90_000)] == [350, 500, 900, 900]
    asked = []
    agent = Agent("q", ws, chat_json=scripted([]), chat_text=lambda system, user, **k: asked.append(user) or "A digest.", log=lambda *_: None)
    agent._read("T", "word " * 2200)
    assert "at most 500 words" in asked[0]


def test_every_digest_of_a_step_reaches_its_summary(ws):
    seen = []
    memory = Memory(ws, lambda text: seen.append(text) or "short", keep_recent=0, chunk=1)
    memory.add("", "web_fetch", {}, "\n\n==========\n\n".join(f"[source {n}] " + "word " * 1000 + f"end of digest {n}" for n in (1, 2, 3)))
    memory.render()
    assert all(f"end of digest {n}" in seen[0] for n in (1, 2, 3))


def test_a_digest_of_a_long_document_says_how_much_it_was_made_from(ws, monkeypatch):
    monkeypatch.setattr(config, "READER_CHARS", 1000)
    long_tools = Tools(ws, search_fn=fake_search, download_fn=lambda url: ("Long", "word " * 2000),
                       reader=lambda title, text: "digest")
    assert "at most 1000 of the 10000 characters" in long_tools.call("web_fetch", {"urls": ["https://example.com/long"]})
    short_tools = Tools(Workspace(ws.path.parent / "short"), search_fn=fake_search,
                        download_fn=lambda url: ("Short", "word " * 50), reader=lambda title, text: "digest")
    assert "at most" not in short_tools.call("web_fetch", {"urls": ["https://example.com/short"]})


def test_many_searches_in_a_row_bring_a_reminder_to_read(ws, tools):
    agent = make_agent(ws, tools, [search_step(1), search_step(2), search_step(3),
                                   {"action": "web_fetch", "input": {"url": "https://example.com/1"}}, search_step(4)])
    agent.run()
    told = [s.observation for s in agent.memory.steps]
    assert "searches in a row" not in told[1] and "3 searches in a row" in told[2]
    assert "searches in a row" not in told[4]          # reading a page ends the run of searches


def test_the_cap_is_lifted_for_writing_the_report_and_put_back_after(ws, tools):
    seen = {}
    def chat_text(system, user, **kw):
        seen["limit while writing"] = llm.usage.limit
        return "Report [1]."
    llm.usage.reset(limit=0.05)
    agent = make_agent(ws, tools, [], chat_text=chat_text)
    agent.write([])
    assert seen["limit while writing"] is None and llm.usage.limit == 0.05
    def broken(system, user, **kw):
        raise RuntimeError("down")
    agent.chat_text = broken
    assert "could not be reached" in agent.write([]) and llm.usage.limit == 0.05   # put back after a failure too
    llm.usage.reset()


def test_a_digest_that_is_cut_off_is_not_used(ws, monkeypatch):
    def chat_text(system, user, **kw):
        if "read one web page" in system:
            llm.usage.last_finish = "length"
            return "This is a research paper published on 22"
        return "Report."
    agent = Agent("q", ws, chat_json=scripted([{"action": "web_fetch", "input": {"urls": ["https://example.com/a"]}}]),
                  chat_text=chat_text, log=lambda *_: None)
    agent.tools = Tools(ws, search_fn=fake_search, download_fn=fake_download, reader=agent._read)
    agent.run()
    shown = agent.memory.steps[0].observation
    assert "published on 22" not in shown and "Page 1 of" in shown and agent.digests_cut == 1
    assert not list((ws.path / "pages").glob("*.digest.txt"))
    llm.usage.last_finish = None


def test_an_action_that_failed_may_be_tried_again(ws):
    calls = []
    def flaky(query, page=1):
        calls.append(query)
        if len(calls) == 1:
            raise ValueError("all 4 search backends failed")
        return fake_search(query, page)
    tools = Tools(ws, search_fn=flaky, download_fn=fake_download)
    agent = make_agent(ws, tools, [search_step(1), search_step(1), search_step(1)])
    agent.run()
    told = [s.observation for s in agent.memory.steps]
    assert "could not be reached" in told[0] and told[1].startswith("Results for")   # the retry ran
    assert told[2].startswith("You already did exactly this") and len(calls) == 2    # a true repeat is still refused


def test_the_reminder_to_read_counts_only_searches_that_showed_results(ws):
    def nothing(query, page=1):
        return []
    agent = make_agent(ws, Tools(ws, search_fn=nothing, download_fn=fake_download),
                       [search_step(1), search_step(2), search_step(3), search_step(4)])
    agent.run()
    assert not any("searches in a row" in s.observation for s in agent.memory.steps)

    def no_page(url):
        raise ValueError("returned HTTP 403")
    ws2 = Workspace(ws.path.parent / "second")
    agent = make_agent(ws2, Tools(ws2, search_fn=fake_search, download_fn=no_page),
                       [search_step(1), search_step(2), {"action": "web_fetch", "input": {"url": "https://example.com/x"}},
                        search_step(3)])
    agent.run()
    assert "3 searches in a row" in agent.memory.steps[3].observation   # a fetch that failed read nothing


def test_refused_notes_are_counted_even_on_the_step_that_finishes(ws, tools):
    agent = make_agent(ws, tools, [dict(search_step(1), notes=["Guess [9]"]),
                                   {"action": "finish", "input": {}, "notes": ["Another guess [8]", "Plain note"]}])
    agent.run()
    assert agent.notes_refused == 2 and agent.memory.notes == ["Plain note"]


# -- the prompt cache ------------------------------------------------------
def test_a_new_note_or_source_leaves_the_history_before_it_reusable(ws, tools):
    """Each prompt repeats the one before it up to the end of that one's history, although a
    note and a source were added in between."""
    agent = make_agent(ws, tools, [
        {"reason": "", "action": "web_fetch", "input": {"url": f"https://example.com/{i}"},
         "notes": [f"note {i}"]} for i in range(4)])
    agent.work([{"title": "Find prices", "detail": "look them up"}])
    prompts = agent.chat_json.prompts
    assert len(prompts) == 5 and "note 3" in prompts[-1] and "example.com/3" in prompts[-1]
    for step, (before, after) in enumerate(zip(prompts[1:], prompts[2:]), 1):
        reusable = before[: before.index("\n\nYour notes:")]
        assert f"Step {step}\n" in reusable     # the history is in it, up to the latest step
        assert after.startswith(reusable)


def test_tokens_read_from_the_cache_are_counted(monkeypatch):
    monkeypatch.setattr(llm, "usage", llm.Usage())
    llm._charge({"cost": 0.01, "prompt_tokens_details": {"cached_tokens": 700}}, 1000, 10)
    llm._charge({"cost": 0.01, "prompt_tokens_details": None}, 1000, 10)
    llm._charge({"cost": 0.01}, 1000, 10)
    assert llm.usage.as_dict()["cached_tokens"] == 700 and llm.usage.as_dict()["prompt_tokens"] == 3000


def test_what_the_agent_is_looking_for_reaches_the_reader_and_not_the_tool(ws):
    seen = []
    agent = Agent("What do widgets cost?", ws, chat_json=scripted([{"action": "web_fetch", "input": {
        "urls": ["https://example.com/a"], "looking_for": "the price list"}}]),
        chat_text=lambda system, user, **k: seen.append(user) or "A digest.", log=lambda *_: None)
    agent.tools._download = fake_download
    agent.run()
    step = agent.memory.steps[0]
    assert "page was opened: the price list" in seen[0] and "A digest." in step.observation
    assert step.input == {"urls": ["https://example.com/a"]} and step.reason == "the price list"


def test_another_kind_of_work_needs_only_a_mode(ws, tools):
    from deep_research.modes import Mode

    class Haiku(Mode):
        plan_prompt, agent_prompt, report_prompt = "You plan research", "AGENT", "Write a haiku."

        def after(self, action, result, refused):
            return "seventeen"

    prompts = []
    agent = make_agent(ws, tools, [search_step(1)], mode=Haiku,
                       chat_text=lambda system, user, **k: prompts.append(system) or "A haiku.")
    assert agent.run() == "A haiku." and prompts == ["Write a haiku."]
    assert [s.observation for s in agent.memory.steps] == ["seventeen"]


class FakeMCP:
    """Two outside tools: one that reads, and one that changes something."""
    names = {"docs__look", "docs__send"}
    schemas = [tools_module._schema("docs__look", "Look.", {"q": {"type": "string"}}, ["q"])]

    def __init__(self):
        self.calls = []

    def only_reads(self, name):
        return name == "docs__look"

    def call(self, name, args):
        self.calls.append(name)
        return (False, "docs__look could not use that input: no") if args.get("q") == "bad" else (True, "y" * 9000 + " needle")


def test_a_result_from_an_outside_tool_is_a_source_that_can_be_cited_and_searched(ws, tools):
    mcp = FakeMCP()
    look = {"action": "docs__look", "input": {"q": "x"}}
    agent = make_agent(ws, tools, [look, {**look, "notes": ["found [1]"]}, {"action": "docs__look", "input": {"q": "bad"}},
                                   {"action": "find_in_page", "input": {"source": 1, "keyword": "needle"}}], mcp=mcp)
    report = agent.run()
    seen = [s.observation for s in agent.memory.steps]
    assert seen[0].startswith("[source 1] docs__look") and "more characters" in seen[0] and len(seen[0]) < 7000
    assert "already did exactly this" in seen[1] and agent.memory.notes == ["found [1]"]
    assert "could not use that input" in seen[2] and len(ws.sources) == 1     # a failure is not a source
    assert "needle" in seen[3] and "mcp:docs__look" in report
    assert "docs__look" in {s["name"] for s in agent.schemas}


def test_an_outside_tool_that_changes_something_may_be_called_again(ws, tools):
    mcp = FakeMCP()
    mcp.call = lambda name, args: mcp.calls.append(name) or (True, f"balance {len(mcp.calls)}00")
    agent = make_agent(ws, tools, [{"action": "docs__send", "input": {"q": "x"}}] * 2, mcp=mcp)
    agent.run()
    assert mcp.calls == ["docs__send", "docs__send"]
    # Each answer is a source of its own, so what was shown is what is saved and checked.
    assert [s.observation.split("\n")[0][:10] for s in agent.memory.steps] == ["[source 1]", "[source 2]"]
    assert (ws.path / "pages" / "2.txt").read_text(encoding="utf-8") == "balance 200"


def test_a_long_input_to_an_outside_tool_stays_out_of_later_prompts(ws, tools):
    agent = make_agent(ws, tools, [{"action": "docs__look", "input": {"q": "z" * 50_000 + str(n)}} for n in (1, 2)], mcp=FakeMCP())
    agent.run()
    assert all(len(s["url"]) < 300 for s in ws.sources) and len(ws.sources) == 2   # cut, and still told apart


def test_one_reply_out_of_room_costs_a_step_and_two_in_a_row_end_the_loop(ws, tools):
    out = llm.OutOfRoom("empty")
    agent = make_agent(ws, tools, [out, search_step(1), out])
    agent.run()
    assert agent.stopped == "finished" and [s.action for s in agent.memory.steps] == ["invalid", "web_search", "invalid"]
    agent = make_agent(Workspace(ws.path.parent / "b"), tools, [out, out, search_step(1)])
    agent.run()
    assert agent.stopped.startswith("model error") and len(agent.memory.steps) == 1


def test_a_summary_that_cannot_be_made_is_replaced_once_and_the_research_goes_on(ws, tools, monkeypatch):
    monkeypatch.setattr(config, "KEEP_RECENT", 1)
    monkeypatch.setattr(config, "CHUNK_STEPS", 2)
    tried = []

    def chat_text(system, user, **k):
        if "consecutive steps" in system:
            tried.append(user)
            raise llm.OutOfRoom("empty")
        return "Report."
    agent = make_agent(ws, tools, [search_step(i) for i in range(5)], chat_text=chat_text)
    agent.run()
    assert agent.stopped == "finished" and len(agent.memory.steps) == 5 and len(tried) == 2   # one for each group
    assert "no summary could be made" in agent.memory.render() and "q0" in agent.memory.render()
