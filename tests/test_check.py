"""The check of a draft report against its sources: what it may change, and what it may not."""
import json

import pytest

from deep_research import check, config, llm, prompts
from helpers import make_agent

PAGE = ("Servers may omit the mode field in form mode. The limit is 40 requests a minute for new accounts. "
        "Older accounts have no limit.")


def checker(*doubts, line=None, first=None, seen=None, third=()):
    """A chat_json for the looks: the first names the doubts, the second settles them, and the third,
    at the corrected line, has the doubts of `third`."""
    looks = []

    def chat_json(system, user, **kw):
        if seen is not None:
            seen.append((system, user))
        if system == prompts.CHECK:
            looks.append(user)
            if len(looks) > 1:
                return {"doubts": [{"words": w, "why": "?"} for w in third]}
            return {"doubts": first if first is not None else [{"words": d["words"], "why": "?"} for d in doubts]}
        if system == prompts.CHECK_AGAIN:
            return {"doubts": [{"n": i, **{k: v for k, v in d.items() if k != "words"}}
                               for i, d in enumerate(doubts, 1)], "line": line}
        return {"lines": []}
    return chat_json


def one(line, chat_json, pages=None, cited=(1,)):
    return check.check_line(line, list(cited), pages or {1: PAGE}, chat_json)


CONTRADICTED = {"words": "The limit is 40 requests a minute.", "verdict": "contradicted",
                "quote": "40 requests a minute for new accounts"}


def test_a_contradicted_statement_is_put_right():
    new, why = one("- The limit is 40 requests a minute. [1]",
                   checker(CONTRADICTED, line="- The limit is 40 requests a minute for new accounts. [1]"))
    assert new == "- The limit is 40 requests a minute for new accounts. [1]" and why[0]["verdict"] == "contradicted"


def test_a_line_without_doubts_costs_one_call_and_stays():
    seen = []
    assert one("The limit is 40 requests a minute [1].", checker(seen=seen)) == ("The limit is 40 requests a minute [1].", [])
    assert len(seen) == 1


def test_a_contradiction_needs_words_that_are_in_the_source():
    line = "The limit is 40 requests a minute. [1]"
    made_up = {**CONTRADICTED, "quote": "the limit was abolished"}
    assert one(line, checker(made_up, line="There is no limit. [1]")) == (line, [])


def test_what_the_page_does_say_is_not_taken_out_as_absent():
    line = "New accounts may send `40 requests` a minute. [1]"
    absent = {"words": "New accounts may send `40 requests` a minute.", "verdict": "absent"}
    assert one(line, checker(absent, line="Accounts have limits. [1]")) == (line, [])


def test_the_reports_own_reasoning_is_not_taken_out_as_absent():
    line = "The limit is 40 requests a minute for new accounts [1]. That agrees with the older survey."
    absent = {"words": "That agrees with the older survey.", "verdict": "absent"}
    assert one(line, checker(absent, line="The limit is 40 requests a minute for new accounts [1].")) == (line, [])
    cited = "The limit is strict [1]. That was found in the older survey [1]."
    absent = {"words": "That was found in the older survey", "verdict": "absent"}
    assert one(cited, checker(absent, line="The limit is strict [1]."))[0] == "The limit is strict [1]."


def test_a_change_in_another_sentence_is_undone():
    line = "It was checked on 9 December 2026 [1]. The limit is 40 requests a minute. It is strict [1]."
    new, _ = one(line, checker(CONTRADICTED, line="It was checked on 8 December 2026 [1]. The limit is 40 requests a minute "
                                                  "for new accounts. It is very strict [1]."))
    assert new == ("It was checked on 9 December 2026 [1]. The limit is 40 requests a minute for new accounts. "
                   "It is strict [1].")


@pytest.mark.parametrize("wrong", [
    "The limit is 40 requests a minute for 1,500 new accounts. [1]",   # a figure from nowhere
    "The limit is 40 requests a minute for new accounts. [1][9]",      # a source that was not shown
    "The limit is 40 requests a minute for new accounts.",             # its citation lost
    "The limit is 40 requests a minute for new accounts" + ", and more" * 40 + ". [1]"])
def test_a_correction_that_brings_in_something_else_is_refused(wrong):
    line = "The limit is 40 requests a minute. [1]"
    assert one(line, checker(CONTRADICTED, line=wrong)) == (line, [])


def test_a_figure_nobody_doubted_may_not_go():
    line = "From 2,500 tests, the limit is strict for all. [1]"
    doubt = {"words": "strict for all", "verdict": "contradicted", "quote": "Older accounts have no limit."}
    assert one(line, checker(doubt, line="The limit is strict for new accounts. [1]")) == (line, [])


def test_a_table_row_keeps_its_cells():
    row = "| Limit | 40 for all | yes [1] |"
    doubt = {"words": "40 for all", "verdict": "contradicted", "quote": "40 requests a minute for new accounts"}
    assert one(row, checker(doubt, line="| Limit | 40 for new accounts [1] |")) == (row, [])
    assert one(row, checker(doubt, line="| Limit | 40 for new accounts | yes [1] |"))[0] == "| Limit | 40 for new accounts | yes [1] |"


def test_a_statement_from_another_page_gains_its_citation():
    pages = {1: PAGE, 2: "The zephyr release shipped with a rewritten scheduler."}
    doubt = {"words": "The zephyr release has a rewritten scheduler.", "verdict": "elsewhere", "source": 2,
             "quote": "shipped with a rewritten scheduler"}
    line = "The zephyr release has a rewritten scheduler. Limits apply [1]."
    seen = []
    new, _ = one(line, checker(doubt, line="The zephyr release has a rewritten scheduler [2]. Limits apply [1].", seen=seen), pages)
    assert new == "The zephyr release has a rewritten scheduler [2]. Limits apply [1]."
    assert "Source [2]" not in seen[0][1] and "Source [2]" in seen[1][1]   # only the second look reads further


def test_doubts_are_settled_with_the_whole_page():
    """A table's figures were once taken for the page's conclusion, which the fragment did not show."""
    filler = "Nothing of interest is written in this sentence about gardens. " * 600
    pages = {1: filler + "The quokka setting defaults to seventeen. " + filler + "Under the older prices the order is the reverse."}
    seen = []
    one("Gardens are described, and the quokka setting exists. [1]",
        checker({"words": "the quokka setting exists", "verdict": "stated"}, line="", seen=seen), pages)
    assert "the order is the reverse" not in seen[0][1] and pages[1] in seen[1][1]


def test_of_a_very_long_page_the_opening_and_the_parts_about_the_doubt_are_shown(monkeypatch):
    monkeypatch.setattr(config, "CHECK_PAGE_CHARS", 20000)
    filler = "Nothing of interest is written in this sentence about gardens. " * 900
    pages = {1: "A report on quolls. " + filler + "The quokka setting defaults to seventeen." + filler}
    seen = []
    one("Gardens are described, and the quokka setting exists. [1]",
        checker({"words": "the quokka setting exists", "verdict": "stated"}, line="", seen=seen), pages)
    assert "A report on quolls" in seen[1][1] and "defaults to seventeen" in seen[1][1] and len(seen[1][1]) < 25000


def test_a_correction_with_a_fault_of_its_own_is_taken_back():
    line, better = "The limit is 40 requests a minute. [1]", "The limit is 40 requests a minute for new accounts. [1]"
    assert one(line, checker(CONTRADICTED, line=better, third=["for new accounts"])) == (line, [])
    # A doubt about what the line said before is no reason to take the correction back.
    assert one(line, checker(CONTRADICTED, line=better, third=["requests a minute"]))[0] == better


def test_lines_that_cannot_be_checked_are_kept_and_counted(ws):
    ws.add_source("https://example.com", "Limits", PAGE)

    def down(system, user, **kw):
        raise RuntimeError("down")
    body = "# Limits\n\nThe limit is 40 requests a minute [1]."
    new, record = check.check_report(body, ws, down)
    assert new == body and record["not_checked"] == 1 and record["changed"] == []


def test_the_summary_is_brought_in_line_with_a_correction(ws):
    ws.add_source("https://example.com", "Limits", PAGE)
    line = "The limit is 40 requests a minute. [1]"

    def chat_json(system, user, **kw):
        if system == prompts.CHECK_UNCITED:
            assert "Was: " + line in user
            return {"lines": [{"n": 1, "words": "everyone is limited", "replacement": "new accounts are limited"},
                              {"n": 2, "words": "Nothing else", "replacement": "Some 900 things"}]}
        return checker(CONTRADICTED, line="The limit is 40 requests a minute for new accounts. [1]")(system, user)
    new, record = check.check_report(f"In short, everyone is limited.\n\nNothing else matters.\n\n{line}", ws, chat_json)
    assert new == ("In short, new accounts are limited.\n\nNothing else matters.\n\n"
                   "The limit is 40 requests a minute for new accounts. [1]")
    assert len(record["changed"]) == len(record["uncited_changed"]) == 1


def test_the_agent_keeps_its_draft_and_the_corrections(ws, tools):
    agent = make_agent(ws, tools, [])
    ws.add_source("https://example.com", "Limits", PAGE)
    agent.chat_text = lambda system, user, **k: "The limit is 40 requests a minute. [1]"
    agent.chat_json = checker(CONTRADICTED, line="The limit is 40 requests a minute for new accounts. [1]")
    llm.usage.reset(limit=0.0)    # the research money is gone: the check has its own
    report = agent.write([])
    assert "for new accounts. [1]" in report and "## Sources" in report
    assert (ws.path / "draft.md").read_text(encoding="utf-8") == "The limit is 40 requests a minute. [1]"
    assert len(json.loads((ws.path / "check.json").read_text(encoding="utf-8"))["changed"]) == 1
    assert (agent.checked["cited_lines"], agent.checked["changed"], llm.usage.limit) == (1, 1, 0.0)


def test_the_check_can_be_switched_off(ws, tools, monkeypatch):
    monkeypatch.setattr(config, "CHECK_REPORT", False)
    agent = make_agent(ws, tools, [])
    agent.write([])
    assert agent.checked is None and not (ws.path / "draft.md").exists()


def test_how_a_reply_ended_belongs_to_the_thread_that_asked():
    import threading
    llm.usage.reset()
    t = threading.Thread(target=lambda: setattr(llm.usage, "last_finish", "length"))
    t.start(), t.join()
    assert llm.usage.last_finish is None
