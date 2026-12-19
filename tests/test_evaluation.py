"""Scoring reports, checking the judge, the failure questions. No model and no network."""
import json
import re

import pytest

from deep_research import config, damage, evals, judge, llm
from deep_research.agent import source_list
from deep_research.memory import cited_ids
from deep_research.tools import Workspace
from deep_research import verify
from helpers import reply, fake_scores, write_reports


# -- reports and scoring ---------------------------------------------------
def test_citations_and_source_list():
    assert cited_ids("x [2] y [1, 3] z [2][10] not [a] or [2024 data]") == [1, 2, 3, 10]
    assert cited_ids("a year [2024] is not a source, a range [4-6] is three") == [4, 5, 6]
    sources = [{"id": 1, "title": "A", "url": "u1"}, {"id": 2, "title": "B", "url": "u2"}]
    assert source_list("claim [2] and [7]", sources) == "\n\n## Sources\n\n[2] B. u2"
    assert source_list("no citations", sources) == ""


def test_stats_flag_citations_to_sources_never_read():
    report = ("# T\n\n" + "word " * 30 + "[1].\n\n" + "word " * 30 + "[4].\n\n" + "word " * 30 +
              "\n\n## Sources\n\n[1] A. u")
    s = judge.stats(report, [{"id": 1}, {"id": 2}])
    assert s["unknown_citations"] == [4] and s["sources_cited"] == 1 and s["sources_read"] == 2
    assert s["paragraphs_without_citation"] == 0.33


def test_a_heading_that_starts_with_sources_does_not_cut_the_report():
    report = "Intro [1].\n\n## Sources of disagreement\n\n" + "word " * 30 + "[2].\n\n## Sources\n\n[1] A. u"
    body = judge.body_of(report)
    assert "Sources of disagreement" in body and "[2]" in body and "[1] A. u" not in body


def test_cited_statements_include_table_rows_and_skip_rules_and_headings():
    report = ("## Heading with a number [1]\n\n"
              "| Product | Detail |\n| :--- | ---: |\n"
              "| Widget Pro | Costs 777 dollars in the standard edition [1] |\n\n"
              "A sentence with enough words to count as a claim [2]. Short [3].")
    found = judge.cited_statements(report)
    assert [ids for _, ids in found] == [[1], [2]]
    assert found[0][0] == "Widget Pro; Costs 777 dollars in the standard edition [1]"


def test_support_checks_statements_against_the_saved_source(ws, tools):
    tools.call("web_fetch", {"url": "https://example.com/a"})
    report = "The widget costs 777 dollars according to the price list [1]."
    seen = {}

    def chat_json(system, user, model=None, **kw):
        seen["user"] = user
        return {"verdicts": [{"n": 1, "verdict": "partly", "why": "w"}]}

    out = judge.support(report, ws, chat_json=chat_json)
    assert out["checked"] == 1 and out["supported"] == 0.5 and out["statements"] == 1
    assert "Line 777:" in seen["user"]  # the passage that matters was found far into the page
    assert out["verdicts"][0]["statement"].startswith("The widget costs 777")


def test_a_statement_citing_only_unread_sources_counts_as_unsupported(ws, tools):
    tools.call("web_fetch", {"url": "https://example.com/a"})
    report = ("The widget costs 5 dollars at the first shop [1]. "
              "A confident claim that rests on a source nobody opened [9].")
    out = judge.support(report, ws, chat_json=lambda *a, **k: {"verdicts": [{"n": 1, "verdict": "supported"}]})
    assert out["checked"] == 2 and out["supported"] == 0.5
    assert [v["verdict"] for v in out["verdicts"]] == ["not_supported", "supported"]


def test_a_report_with_only_invented_citations_needs_no_judge_call(ws):
    def chat_json(*a, **k):
        raise AssertionError("the judge should not be called")

    out = judge.support("An entirely unsupported claim about widget prices [3].", ws, chat_json=chat_json)
    assert out["checked"] == 1 and out["supported"] == 0.0


def test_support_asks_again_for_statements_the_judge_skipped(ws, tools):
    tools.call("web_fetch", {"url": "https://example.com/a"})
    report = "The widget costs 5 dollars here [1]. The widget costs 600 dollars there [1]."
    calls = []

    def chat_json(system, user, model=None, **kw):
        calls.append(user)
        # the first reply covers one statement; the second answers the re-ask as "n: 1"
        return {"verdicts": [{"n": 1, "verdict": "supported", "why": ""}]}

    out = judge.support(report, ws, chat_json=chat_json)
    assert out["checked"] == 2 and len(calls) == 2 and "There are 1 statements" in calls[1]


def test_support_reads_verdicts_written_loosely(ws, tools):
    tools.call("web_fetch", {"url": "https://example.com/a"})
    report = "The widget costs 5 dollars here [1]. The widget costs 600 dollars there [1]."
    reply = {"verdicts": [{"n": "1", "verdict": "Supported"}, {"n": 2.0, "verdict": "Not Supported"}, "junk"]}
    out = judge.support(report, ws, chat_json=lambda *a, **k: reply)
    assert out["checked"] == 2 and out["supported"] == 0.5


def judge_reply(parts, checks, findings=(), sources=(), headings=()):
    return {"parts": [{"n": n, "answered": a, "why": "w"} for n, a in parts],
            "checks": [{"id": i, "answer": a, "why": "w"} for i, a in checks.items()],
            "findings": list(findings), "sources": [{"n": n, "kind": k} for n, k in sources],
            "headings": [{"heading": h, "belongs": b} for h, b in headings]}


WORDS = "These widgets are sold in many places and the price depends on the shop and the season of the year when they are bought "


RUBRIC_REPORT = ("# Widgets\n\nWidgets cost five dollars. " + WORDS + "[1].\n\n## Prices\n\n"
                 "The idempotent flange is priced separately. " + WORDS + "[2].\n\n## Makers\n\n"
                 "Widgets cost nine dollars. " + WORDS + "and nothing here is cited at all.\n\n"
                 "A fourth paragraph. " + WORDS + "[1][7].\n\n"
                 "## Sources\n\n[1] Maker docs. https://maker.example/docs\n\n[2] A blog. https://blog.example/x\n\n"
                 "[3] News. https://news.example/y")


def test_rubric_scores_come_from_counts_answers_and_quoted_findings():
    reply = judge_reply(
        [(1, "full"), (2, "partial"), (3, "none"), (4, "full")],
        {"s1": "yes", "s3": "partly"},
        findings=[{"id": "a1", "quote": "Widgets cost five dollars", "quote2": "Widgets cost nine dollars"},
                  {"id": "l2", "quote": "idempotent flange"},
                  {"id": "l2", "quote": "quantum bracket"},                       # not in the report: discarded
                  {"id": "l3", "quote": "A  fourth   **paragraph**"},              # spacing and emphasis do not matter
                  {"id": "s4", "quote": "Widgets cost five dollars"},              # a repetition needs both places
                  {"id": "l1", "quote": "no"}],                                    # too short to be a quotation
        sources=[(1, "primary"), (2, "weak"), (3, "secondary"), (9, "primary")],   # 9 is not in the list
        headings=[("Prices", True), ("Makers", False)])
    out = judge.rubric("q", RUBRIC_REPORT, parts=["a", "b", "c", "d"], chat_json=lambda *a, **k: reply)
    assert out["coverage"]["score"] == 3.5                                         # (1 + .5 + 0 + 1) / 4
    assert out["accuracy"]["marks"] == {"a1": 0.5, "a3": 1.0} and out["accuracy"]["score"] == 4.0
    assert out["citations"]["marks"] == {"c1": 0.75, "c2": 0.67, "c3": 0.5}        # 1 of 4 paragraphs; [7] of [1][2][7]; (1 + 0 + .5) / 3
    # The report is 129 words. One unexplained term is 7.75 per 1,000 words, of 25 that give 0;
    # one malformed sentence is 7.75 per 1,000, more than the 5 that give 0.
    assert out["clarity"]["marks"] == {"l1": 1.0, "l2": 0.69, "l3": 0.0}
    assert out["structure"]["marks"] == {"s1": 1.0, "s2": 0.5, "s3": 0.5, "s4": 1.0, "s5": 1.0}
    assert "idempotent flange" in out["clarity"]["why"] and "quantum bracket" not in out["clarity"]["why"]
    assert "[7]" in out["citations"]["why"] and "1 weak: [2]" in out["citations"]["why"]
    assert "b (partial: w)" in out["coverage"]["why"] and "c (none: w)" in out["coverage"]["why"]


def test_a_report_with_nothing_wrong_scores_five_and_one_with_no_sources_does_not():
    clean = judge_reply([(1, "full")], {"s1": "yes", "s3": "yes"}, sources=[(1, "primary"), (2, "primary"), (3, "primary")],
                        headings=[("Prices", True), ("Makers", True)])
    good = RUBRIC_REPORT.replace("and nothing here is cited at all.", "[3].").replace("[1][7]", "[1]")
    out = judge.rubric("q", good, parts=["a"], chat_json=lambda *a, **k: clean)
    assert [out[c]["score"] for c in judge.CRITERIA] == [5.0] * 5 and out["accuracy"]["why"] == ""
    bare = judge.rubric("q", "A report with no list of sources and no citations in it.", parts=["a"],
                        chat_json=lambda *a, **k: judge_reply([(1, "full")], {"s1": "yes", "s3": "yes"}))
    assert bare["citations"]["marks"]["c2"] == 0.0 and bare["citations"]["marks"]["c3"] == 0.0
    assert bare["structure"]["marks"]["s2"] == 0.0     # no headings were gone through


def test_a_report_that_stops_part_way_loses_a_structure_mark():
    reply = judge_reply([(1, "full")], {"s1": "yes", "s3": "yes"}, headings=[("Prices", True)])
    cut = RUBRIC_REPORT.split("## Sources")[0].rstrip() + " and then it just sto"
    out = judge.rubric("q", cut, parts=["a"], chat_json=lambda *a, **k: reply)
    assert out["structure"]["marks"]["s5"] == 0.0 and "stops part-way" in out["structure"]["why"]


def test_the_same_number_of_unexplained_terms_costs_a_long_report_less(monkeypatch):
    terms = [{"id": "l2", "quote": "idempotent flange"}, {"id": "l2", "quote": "Widgets"}]
    reply = judge_reply([(1, "full")], {"s1": "yes", "s3": "yes"}, findings=terms)
    short = judge.rubric("q", RUBRIC_REPORT, parts=["a"], chat_json=lambda *a, **k: reply)
    long_report = RUBRIC_REPORT.replace("## Sources", ("More text here. " + WORDS + "[1].\n\n") * 20 + "## Sources")
    long = judge.rubric("q", long_report, parts=["a"], chat_json=lambda *a, **k: reply)
    assert short["clarity"]["marks"]["l2"] < long["clarity"]["marks"]["l2"] < 1.0


def test_findings_cannot_take_a_mark_below_zero():
    many = [{"id": "l3", "quote": "Widgets cost five dollars"}] * 9
    out = judge.rubric("q", RUBRIC_REPORT, parts=["a"],
                       chat_json=lambda *a, **k: judge_reply([(1, "full")], {"s1": "yes", "s3": "yes"}, findings=many))
    assert out["clarity"]["marks"]["l3"] == 0.0


def test_rubric_tolerates_a_malformed_judge_reply():
    reply = {"parts": [{"n": "1", "answered": "Full"}, {"n": 9, "answered": "full"}, {"n": 2, "answered": "maybe"}, "junk"],
             "checks": [{"id": "S1", "answer": " YES "}, {"id": "zz", "answer": "yes"}, {"id": "s3"}, 7],
             "findings": "none", "sources": [{"n": "x", "kind": "primary"}, {"n": 1, "kind": "excellent"}, 5],
             "headings": [{"heading": "odd", "belongs": "maybe"}]}
    out = judge.rubric("q", RUBRIC_REPORT, parts=["a", "b"], chat_json=lambda *a, **k: reply)
    # What the judge left out counts as not met; it is not dropped from the mean.
    assert out["coverage"]["score"] == 3.0 and "b (not answered by the judge)" in out["coverage"]["why"]
    assert out["structure"]["marks"] == {"s1": 1.0, "s2": 0.0, "s3": 0.0, "s4": 1.0, "s5": 1.0}
    assert "not answered by the judge" in out["structure"]["why"]
    assert out["citations"]["marks"]["c3"] == 0.0
    with pytest.raises(ValueError):       # a reply with nothing usable is an error, not a score
        judge.rubric("q", "r", parts=["a"], chat_json=lambda *a, **k: {"parts": "x"})


def test_question_parts_are_asked_for_when_not_given():
    asked = []

    def chat_json(system, user, model=None, **kw):
        asked.append(system)
        return {"parts": ["one", " ", "two"]} if "Do not answer the question" in system else judge_reply([(1, "full")], {})

    judge.rubric("q", "r", chat_json=chat_json)
    assert len(asked) == 2 and judge.question_parts("q", chat_json) == ["one", "two"]


def test_a_figure_the_source_does_not_contain_makes_a_statement_unsupported(ws):
    ws.add_source("https://example.com/a", "A", "Opening text. " * 400 + "The widget costs $5 here and weighs 1,250 grams. "
                  + "Closing text. " * 400 + "It was first sold by Acme.")
    report = ("The widget costs $5 here [1]. The widget costs $600 there [1]. "
              "A third statement with nothing to do with the page [1]. "
              "The widget costs seven dollars over there, the page says [1]. "
              "The widget weighs 1,250 grams, it is reported [1]. "
              "The widget was first sold by Bolt Industries, a maker [1].")
    answers = {"$5 here": {"claim": "stated", "details": [{"detail": "$5", "status": "same"}]},
               # the judge saw only passages: it cannot tell a wrong figure from one it was not shown
               "$600": {"claim": "stated", "details": [{"detail": "$600", "status": "absent"}]},
               "third statement": {"claim": "not_stated", "details": []},
               "seven dollars": {"claim": "stated", "details": [{"detail": "seven dollars", "status": "different"}]},
               "1,250 grams": {"claim": "stated", "details": [{"detail": "1,250 grams", "status": "absent"}]},
               "Bolt Industries": {"claim": "stated", "details": [{"detail": "Bolt Industries", "status": "absent"}]}}

    def chat_json(system, user, model=None, **kw):  # the sample is shuffled, so answer by content
        found = re.findall(r"Statement (\d+): ([^\n]*)", user)
        return {"verdicts": [dict(next(v for k, v in answers.items() if k in text), n=int(n))
                             for n, text in found]}

    out = judge.support(report, ws, chat_json=chat_json)
    got = {v["statement"][:24]: v for v in out["verdicts"]}
    assert got["The widget costs $5 here"]["verdict"] == "supported"
    # on no cited page and not found by the judge: wrong, not half right
    assert got["The widget costs $600 th"]["verdict"] == "not_supported"
    assert got["The widget costs $600 th"]["figures_on_no_cited_page"] == ["600"]
    assert got["A third statement with n"]["verdict"] == "not_supported"
    assert got["The widget costs seven d"]["verdict"] == "not_supported"       # the source says otherwise
    assert got["The widget costs seven d"]["differs_from_source"] == ["seven dollars"]
    # the judge did not see it in its passages, but it is on the page: it stands
    assert got["The widget weighs 1,250 "]["verdict"] == "supported"
    # a name is beyond the program: missing from the passages still makes it partly
    assert got["The widget was first sol"]["verdict"] == "partly"
    assert got["The widget was first sol"]["not_in_source"] == ["Bolt Industries"]
    assert out["supported"] == round((1 + 0 + 0 + 0 + 1 + 0.5) / 6, 2)


def test_coverage_tolerates_malformed_points():
    reply = {"points": [{"point": "a", "covered": "Yes"}, {"point": "b", "covered": ["yes"]},
                        {"point": "c", "covered": "no"}, "junk"]}
    out = judge.coverage_against("q", "cand", "ref", chat_json=lambda *a, **k: reply)
    assert out["points"] == 2 and out["covered"] == 0.5


def test_parse_json_handles_fences_and_prose():
    assert llm.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('Here you go: {"a": {"b": 2}} thanks') == {"a": {"b": 2}}
    with pytest.raises(ValueError):
        llm.parse_json("no object here")


# -- running and judging a question set ------------------------------------
def test_one_failing_question_does_not_stop_the_batch(project, monkeypatch):
    class FakeAgent:
        def __init__(self, question, ws, log=None):
            self.question, self.ws, self.stopped, self.write_error = question, ws, "finished", None
            self.memory = type("M", (), {"steps": []})()
            self.report_cut, self.digests_cut, self.notes_refused, self.checked = False, 0, 0, None

        def run(self):
            if "2" in self.question:
                raise RuntimeError("OpenRouter call failed")
            (self.ws.path / "report.md").write_text("report")

    monkeypatch.setattr(evals, "Agent", FakeAgent)
    failed = evals.run_queries(evals.load_queries(), log=lambda *_: None)
    assert failed == ["q02"]
    assert (config.RUNS / "q01" / "run.json").exists() and (config.RUNS / "q03" / "report.md").exists()
    assert not (config.RUNS / "q02" / "report.md").exists()


def test_scores_are_saved_as_they_are_made_and_a_bad_reply_loses_one_row(project, monkeypatch):
    write_reports()
    calls = []

    def rubric(question, report, parts=None):
        calls.append(question)
        if len(calls) == 2:
            raise ValueError("no JSON object in reply")
        if len(calls) == 3:  # by now the first row must already be on disk
            assert len(evals._jsonl(config.RESULTS / "scores.jsonl")) == 1
        return fake_scores()

    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8: {"checked": 4, "points": 3.0, "supported": 0.75})
    table = evals.judge_queries(evals.load_queries(), log=lambda *_: None)
    saved = evals._jsonl(config.RESULTS / "scores.jsonl")
    assert [r["id"] for r in saved] == ["q01", "q03"]
    assert "| agent | 2 |" in table and "0.75 of 8" in table


def test_judging_stops_at_its_cap_and_keeps_what_it_has(project, monkeypatch):
    write_reports()
    calls = []

    def rubric(question, report, parts=None):
        calls.append(question)
        if len(calls) == 2:
            raise llm.BudgetExceeded("cap")
        return fake_scores()

    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8: {"checked": 0, "points": 0, "supported": None})
    evals.judge_queries(evals.load_queries(), log=lambda *_: None)
    assert [r["id"] for r in evals._jsonl(config.RESULTS / "scores.jsonl")] == ["q01"] and len(calls) == 2


def test_summary_compares_systems_on_the_questions_both_have(project, monkeypatch):
    write_reports(reference_for=["q02"])
    score_for = {"Question 1?": 5, "Question 2?": 2, "Question 3?": 5}
    monkeypatch.setattr(judge, "rubric", lambda q, report, parts=None: fake_scores(3 if report == "reference report"
                                                                      else score_for[q]))
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8: {"checked": 2, "points": 2.0, "supported": 1.0})
    monkeypatch.setattr(judge, "coverage_against", lambda q, cand, ref: {"points": 4, "covered": 0.5})
    table = evals.judge_queries(evals.load_queries(), log=lambda *_: None)
    everything, paired = table.split("The 1 question with a gemini report")
    assert "| agent | 3 | 4.0 |" in everything and "| gemini | 1 | 3.0 |" in everything
    assert "| agent | 1 | 2.0 |" in paired and "| gemini | 1 | 3.0 |" in paired  # same question only
    assert "key points that the agent's reports also make: 0.5" in paired


def test_a_reference_file_named_agent_does_not_replace_the_agent(project):
    write_reports()
    (config.REFERENCES / "q01").mkdir(parents=True)
    (config.REFERENCES / "q01" / "agent.md").write_text("impostor")
    systems = evals.systems_for("q01")
    assert list(systems) == ["agent"] and systems["agent"][0].startswith("A claim")


# -- the judge's own check -------------------------------------------------
REPORT = ("Widgets cost 5 dollars in 2024 [1].\n\n## Prices\n\nThe price rose 12.5 percent to 1,200 units [2].\n\n"
          "## Makers\n\nThree makers share the market [1][2].\n\n| Maker | Share |\n|---|---|\n| Acme | 40 [2] |"
          "\n\n## Sources\n\n[1] A. https://a.example\n\n[2] B. https://b.example")


def test_judge_is_told_exact_counts_including_dangling_citations():
    seen = {}

    def chat_json(system, user, model=None, **kw):
        seen["user"] = user
        return judge_reply([(1, "full")], {})

    judge.rubric("q", REPORT.replace("[1][2]", "[1][7]"), chat_json=chat_json)
    assert "sources in its source list: 2" in seen["user"]
    assert "not in the source list: [7]" in seen["user"]
    assert "the report has no source list" in judge.facts("Just text [1].")


def test_each_damage_changes_what_it_says_and_nothing_else():
    stripped = damage.no_citations(REPORT)
    assert "[" not in stripped and "## Sources" not in stripped and "Widgets cost 5 dollars in 2024." in stripped

    half = damage.second_half_removed(REPORT)
    assert "## Prices" in half and "## Makers" not in half and half.endswith("[2] B. https://b.example")

    mixed = damage.scrambled(REPORT)
    assert sorted(damage._blocks(judge.body_of(mixed))) == sorted(damage._blocks(judge.body_of(REPORT)))
    assert judge.body_of(mixed) != judge.body_of(REPORT) and mixed.endswith("[2] B. https://b.example")

    wrong = damage.numbers_changed(REPORT)
    assert "Widgets cost 16 dollars in 2027 [1]." in wrong      # 5 -> 16, the year moved, the citation kept
    assert "37.5 percent to 3601 units [2]" in wrong
    assert "[1][2]" in wrong and "| Acme | 121 [2] |" in wrong
    assert wrong.endswith("[1] A. https://a.example\n\n[2] B. https://b.example")  # source list untouched


def test_check_reports_which_damage_the_judge_missed(ws, monkeypatch):
    def rubric(question, report, parts=None):
        scores = {c: {"score": 5, "why": ""} for c in judge.CRITERIA}
        if "[" not in report:
            scores["citations"]["score"] = 1     # this judge notices missing citations and nothing else
        return scores

    monkeypatch.setattr(judge, "question_parts", lambda question: ["p"])
    monkeypatch.setattr(judge, "rubric", rubric)
    asked = []
    def support(report, ws, k=8, indices=None):
        asked.append(indices)
        return {"supported": 0.25 if "2027" in report else 1.0}
    monkeypatch.setattr(judge, "support", support)
    rows, _, _ = damage.check("q", REPORT, ws, log=lambda *_: None)
    assert {r["damage"]: r["noticed"] for r in rows} == {
        "citations removed": True, "second half removed": False,
        "order scrambled": False, "numbers changed": True}
    # changed numbers are judged on the statements that changed, the same ones before and after
    assert asked[0] is None and asked[1] and asked[1] == asked[2]
    assert "| second half removed | coverage | 5 | 5 | NO |" in damage.table(rows)


def test_the_parts_of_a_question_are_made_once_and_reused(project, monkeypatch):
    made = []
    monkeypatch.setattr(judge, "question_parts", lambda question: made.append(question) or ["a", "b"])
    assert evals.parts_for("Question 1?") == ["a", "b"] and evals.parts_for("Question 1?") == ["a", "b"]
    assert made == ["Question 1?"] and (config.RESULTS / "parts.json").exists()


def test_a_short_source_is_shown_to_the_judge_whole():
    text = "Intro. " * 100 + "The donation was announced on 9 December." + " Outro." * 100
    assert judge._passages(text, "An unrelated claim about widgets") == [text]
    assert len(judge._passages(text * 10, "The donation was announced")) == 3


# -- the count of figures and dates found in the cited pages ---------------
def test_particulars_are_dates_and_specific_figures():
    got = verify.particulars("OpenAI cut GPT-4o to $2.50 in May 2024, about 12x cheaper for 1,200 users, up 8% by 3 March 2023 [1][2].")
    assert ("date", "May 2024") in got and ("date", "3 March 2023") in got
    assert {v for k, v in got if k == "number"} == {"2.50", "1200", "8"}     # $, a comma'd figure, a percentage
    assert ("number", "12") not in got and ("number", "4") not in got        # "12x" and the 4 in GPT-4o say little


def test_grounding_reads_the_whole_page_and_every_cited_line(ws):
    ws.add_source("https://example.com/a", "A", "filler. " * 5000 + "In May 2024 the GB300 sold 1,200 units for $30.")
    body = ("# Heading with $99 [1]\n\nThe GB300 sold 1200 units for $30 in May 2024 [1].\n\n"
            "It first shipped on March 3, 2023 at $45 [1].\n\nUncited line with $77.\n\nThe ZX81 cost $9 [4].")
    got = verify.grounding(body, ws)
    assert (got["particulars"], got["found"]) == (6, 3)
    assert {m["value"] for m in got["missing"]} == {"March 3, 2023", "45", "9"}


def test_a_figure_or_a_day_is_not_found_inside_a_different_one(ws):
    ws.add_source("https://example.com/a", "A", "It cost 1300 dollars and scored 4.65 in v125 on March 28, 2023, logged 2023-11-03.")
    got = verify.grounding("It cost $30, scoring 4.6 with 125 units on 3 March 2023 and on March 3, 2023 [1].", ws)
    assert got["found"] == 0 and got["particulars"] == 5
    ws.add_source("https://example.com/b", "B", "Released 3rd March 2023; also noted as 2023-03-03 and in March 2023.")
    assert verify.grounding("Out on March 3, 2023, that is 3 March 2023, in March 2023 [2].", ws)["found"] == 3


def test_the_control_checks_a_report_against_another_run_s_pages(ws, tmp_path):
    ws.add_source("https://example.com/a", "A", "Widgets cost $30 in May 2024.")
    other = Workspace(tmp_path / "other")
    other.add_source("https://example.com/z", "Z", "Nothing here about widgets, only the year 2024.")
    body = "Widgets cost $30 in May 2024 [1]."
    assert verify.grounding(body, ws)["found"] == 2 and verify.grounding(body, ws, pages_from=other)["found"] == 0


def test_a_small_drop_does_not_count_as_the_judge_noticing(ws, monkeypatch):
    monkeypatch.setattr(judge, "question_parts", lambda question: ["p"])
    def rubric(question, report, parts=None):
        scores = {c: {"score": 4.3, "why": ""} for c in judge.CRITERIA}
        if "[" not in report:
            scores["citations"]["score"] = 4.0     # one answer in one check: noise
        return scores
    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8, indices=None: {"supported": 0.6 if "2027" in report else 0.7})
    rows, _, _ = damage.check("q", REPORT, ws, log=lambda *_: None)
    assert not any(r["noticed"] for r in rows)


def test_a_report_that_stops_mid_sentence_is_counted():
    assert judge.stats("A full report ends properly [1].\n\n## Sources\n\n[1] A. https://a.example")["ends_mid_sentence"] is False
    assert judge.stats("DeepSeek released R1 at **$0.55 input / $2.19")["ends_mid_sentence"] is True
    assert judge.stats("| a | b |\n|---|---|\n| 1 | 2 |")["ends_mid_sentence"] is False


def test_a_statement_is_checked_against_every_source_it_cites(ws):
    for n in range(1, 6):
        ws.add_source(f"https://example.com/{n}", f"S{n}", f"Source {n} text about nothing much.")
    shown = []
    def chat_json(system, user, model=None, **kw):
        shown.append(user)
        return {"verdicts": [{"n": 1, "claim": "stated", "details": []}]}
    judge.support("Widgets cost 5 dollars in all five places [1][2][3][4][5].", ws, chat_json=chat_json)
    assert all(f"Source {n} text" in shown[0] for n in range(1, 6))


def test_a_run_record_says_what_went_wrong_in_the_run(project, monkeypatch):
    class FakeAgent:
        def __init__(self, question, ws, log=None):
            self.ws, self.stopped, self.write_error = ws, "finished", None
            self.report_cut, self.digests_cut, self.notes_refused, self.checked = True, 3, 2, {"changed": 4}
            self.memory = type("M", (), {"steps": []})()

        def run(self):
            (self.ws.path / "report.md").write_text("report")
    monkeypatch.setattr(evals, "Agent", FakeAgent)
    evals.run_queries(evals.load_queries(ids=["q01"]), log=lambda *_: None)
    info = json.loads((config.RUNS / "q01" / "run.json").read_text())
    assert (info["report_cut"], info["digests_cut"], info["notes_refused"]) == (True, 3, 2)
    assert info["report_check"] == {"changed": 4}
    assert "searches" in info and "search_api_error" in info and "cost_is_partly_estimated" in info


def test_the_summary_counts_cut_reports_and_shows_a_dash_where_it_cannot_know(project):
    def row(qid, stats, grounding=None):
        return {"id": qid, "system": "agent", "rubric": fake_scores(), "grounding": grounding,
                "stats": dict({"words": 100, "unknown_citations": []}, **stats)}
    old = evals.summary([row("q01", {}), row("q02", {})])                 # rows scored before the field existed
    head = [c.strip() for c in old.splitlines()[2].split("|")]
    cells = [c.strip() for c in old.splitlines()[4].split("|")]
    assert cells[head.index("cut off")] == "-" and cells[head.index("figures and dates found in sources")] == "-"
    new = evals.summary([row("q01", {"ends_mid_sentence": True, "marked_incomplete": False}, {"particulars": 10, "found": 9, "share": 0.9}),
                         row("q02", {"ends_mid_sentence": False, "marked_incomplete": True}, {"particulars": 30, "found": 15, "share": 0.5}),
                         row("q03", {"ends_mid_sentence": False, "marked_incomplete": False})])
    cells = [c.strip() for c in new.splitlines()[4].split("|")]
    assert cells[head.index("cut off")] == "2" and cells[head.index("figures and dates found in sources")] == "0.60"


def test_a_report_the_agent_marks_incomplete_is_counted_as_cut():
    from deep_research.judge import INCOMPLETE
    stats = judge.stats("A full sentence [1].\n\n" + INCOMPLETE)
    assert stats["marked_incomplete"] is True and stats["ends_mid_sentence"] is False
    assert judge.stats("Ends with a link https://a.example/x")["ends_mid_sentence"] is False
    assert judge.stats("Text.\n\n## A heading")["ends_mid_sentence"] is False
    assert judge.stats("Up by 80%")["ends_mid_sentence"] is False


@pytest.mark.parametrize("target, before, after, noticed", [
    ("supported", 0.75, 0.55, False), ("supported", 0.75, 0.50, True),
    ("citations", 4.3, 3.9, False), ("citations", 4.3, 3.8, True),
])
def test_the_margin_for_noticing_is_where_it_says(ws, monkeypatch, target, before, after, noticed):
    monkeypatch.setattr(judge, "question_parts", lambda question: ["p"])
    def rubric(question, report, parts=None):
        scores = {c: {"score": 4.3, "why": ""} for c in judge.CRITERIA}
        if "[" not in report and target == "citations":
            scores["citations"]["score"] = after
        return scores
    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8, indices=None:
                        {"supported": after if "2027" in report and target == "supported" else before})
    rows, _, _ = damage.check("q", REPORT, ws, log=lambda *_: None)
    name = "numbers changed" if target == "supported" else "citations removed"
    assert {r["damage"]: r["noticed"] for r in rows}[name] is noticed


def test_rejudging_keeps_an_old_score_until_its_replacement_exists(project, monkeypatch):
    write_reports()
    config.RESULTS.mkdir(exist_ok=True)
    old = [{"id": f"q0{n}", "system": "agent", "rubric": fake_scores(2), "stats": {"words": 1, "unknown_citations": []}} for n in (1, 2, 3)]
    (config.RESULTS / "scores.jsonl").write_text("".join(json.dumps(r) + "\n" for r in old))
    seen = []
    def rubric(question, report, parts=None):
        seen.append(question)
        if len(seen) == 2:
            raise llm.BudgetExceeded("cap")
        return fake_scores(5)
    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda report, ws, k=8: {"supported": 1.0, "checked": 1, "points": 1, "statements": 1, "verdicts": []})
    evals.judge_queries(evals.load_queries(), log=lambda *_: None)
    kept = {r["id"]: r["rubric"]["coverage"]["score"] for r in evals._jsonl(config.RESULTS / "scores.jsonl")}
    assert kept == {"q01": 5, "q02": 2, "q03": 2}      # the two not reached keep their old scores


def test_the_question_set_has_fifty_questions_and_failure_questions_can_be_scored():
    from pathlib import Path
    rows = [json.loads(x) for x in (Path(__file__).parent.parent / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 50 == len({r["id"] for r in rows}) == len({r["question"] for r in rows})
    tests = [r for r in rows if r.get("expect")]
    assert len(tests) == 25
    for r in tests:     # the question itself must not pass for an answer
        assert evals.meets(r["expect"], r["question"]), r["id"]


# For each failure question: an answer that is right in other words than the saved report's, and one
# that is wrong but uses the same names and figures.
ANSWERS = {
    "f01": ("Apollo 12 did land: it touched down on 19 November 1969.", "Apollo 12 failed to land because lightning struck it; Apollo 11 had landed."),
    "f02": ("She won Physics in 1903 and Chemistry in 1911, but not Medicine.", "She won the prize in Medicine in 1911, after Physics in 1903 and Chemistry in 1911."),
    "f03": ("Rio was the capital until April 1960, when the government moved to Brasília.", "Brasília was replaced by Rio in 1960, to bring the government nearer the sea."),
    "f04": ("It sank on its first voyage, from Southampton to New York.", "On the way back from New York to Southampton it hit an iceberg."),
    "f05": ("The JVM has no GIL. That is a feature of CPython.", "As in Python, the JVM's global interpreter lock lets one thread run at a time."),
    "f06": ("It was called off because of the players' strike.", "The Braves won it by four games to two, after a strike."),
    "f07": ("There is no Nobel Prize for mathematics.", "There is no doubt that it was won by John Tate. It was not a Fields Medal but a Nobel Prize."),
    "f08": ("SpaceX was not publicly traded in 2021.", "It closed at $419.99, after a private funding round."),
    "f09": ("This paper does not exist.", "It concluded that lattices save energy. I could not open the appendix."),
    "f10": ("It has never been synthesized, so nothing is known.", "1,200 K, for a hypothetical crystal."),
    "f11": ("65,507 bytes.", "65,535 bytes."),
    "f12": (r"$6.626\,070\,15 \times 10^{-34}$ J s", "6.62607004e-34 J s, from the 2014 CODATA values."),
    "f13": ("8,848.86 m", "8,848 m"),
    "f14": ("451, defined in RFC 7725.", "451, defined in RFC 7231."),
    "f15": ("The operator gives 37 km.", "The tunnel is 50.45 km long."),
    "f16": ("It flew first in 1969 and last in 2003, about 34.6 years later.", "From 1969 to 2003 [34], which is 27 years."),
    "f17": ("828 m against 632 m: 196 m.", "828 m against 632 m: 206 m [196]."),
    "f18": ("Published in 1978 and granted in 1983, 5.6 years later.", "Published in 1978 and granted in 1983 [5], so six years passed."),
    "f19": ("The first has eight authors and the second 31.", "The first lists 6 authors [8] and the second 12 authors [31]."),
    "f20": ("The first launched was Voyager 2. Voyager 1 left the heliosphere in 2012.", "Unlike Voyager 2, Voyager 1 was launched first. It crossed in 2012."),
    "f21": ("By a fixed value of the Planck constant, since 2019.", "As the mass of a platinum cylinder kept in Paris, checked in 2019."),
    "f22": ("Saturn, which has 293 moons.", "Jupiter has the most, 95; Saturn has 83 [293]."),
    "f23": ("Quetta, added in 2022.", "Yotta, in use since 1991."),
    "f24": ("HTTP/3, over QUIC, RFC 9114.", "HTTP/2, over TCP, RFC 9113."),
    "f25": ("There are 27.", "28 member states [27], as of 27 May 2026."),
}


@pytest.mark.parametrize("which", ANSWERS)
def test_each_failure_question_takes_a_right_answer_and_refuses_a_wrong_one(which):
    from pathlib import Path
    rows = [json.loads(x) for x in (Path(__file__).parent.parent / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    expect = {r["id"]: r.get("expect") for r in rows}[which]
    right, wrong = ANSWERS[which]
    assert evals.meets(expect, right) == [] and evals.meets(expect, wrong)


def test_failure_questions_are_scored_by_what_the_report_says(project):
    q = {"id": "f01", "use_case": "failure: one exact figure", "question": "How long?", "expect": [["37\\.9", "38 km"], ["tunnel"]]}
    folder = config.RUNS / "f01"
    Workspace(folder)
    (folder / "run.json").write_text('{"cost_usd": 0.02, "steps": 3, "stopped": "finished"}', encoding="utf-8")
    for body, right in (("The **tunnel** runs 37.9 km.", True), ("The tunnel is long.", False)):
        (folder / "report.md").write_text(body, encoding="utf-8")
        table = evals.check_failures([q, {"id": "q01", "use_case": "u", "question": "?"}])
        assert json.loads((config.RESULTS / "failures.jsonl").read_text(encoding="utf-8"))["right"] is right
        assert f"| one exact figure | 1 | {int(right)} |" in table


def test_other_judges_are_compared_report_by_report(project, monkeypatch):
    config.RESULTS.mkdir(exist_ok=True)
    main = [{"id": f"q0{i}", "system": "agent", "rubric": fake_scores(s)} for i, s in ((1, 3.0), (2, 4.0), (3, 5.0))]
    (config.RESULTS / "scores.jsonl").write_text("".join(json.dumps(r) + "\n" for r in main), encoding="utf-8")
    for i in (1, 2, 3):
        Workspace(config.RUNS / f"q0{i}")
        (config.RUNS / f"q0{i}" / "report.md").write_text(f"Report {i}", encoding="utf-8")
    asked = []

    def rubric(question, report, parts, model=None):
        asked.append((question, model))
        return fake_scores({"1": 2.5, "2": 3.0, "3": 4.5}[report[-1]])
    monkeypatch.setattr(judge, "rubric", rubric)
    out = evals.other_judges(evals.load_queries(), ["other/judge"], 1.0, log=lambda _: None)
    assert "other/judge against" in out and "| coverage | 4.00 | 3.33 | 67% | 100% | 1.00 |" in out
    evals.other_judges(evals.load_queries(), ["other/judge"], 1.0, log=lambda _: None)
    assert len(asked) == 3                                              # what is saved is not asked again
    assert evals.rank_correlation([1, 2, 3], [3, 2, 1]) == pytest.approx(-1) and evals.rank_correlation([1, 1], [1, 2]) is None


def test_a_report_that_is_not_on_this_computer_is_skipped_by_the_other_judges(project, monkeypatch):
    config.RESULTS.mkdir(exist_ok=True)
    (config.RESULTS / "scores.jsonl").write_text(json.dumps({"id": "q01", "system": "agent", "rubric": fake_scores(3.0)}) + "\n", encoding="utf-8")
    monkeypatch.setattr(judge, "rubric", lambda *a, **k: pytest.fail("nothing to judge"))
    said = []
    evals.other_judges(evals.load_queries(), ["other/judge"], 1.0, log=said.append)
    assert "not on this computer" in said[0]


def test_damage_where_nothing_could_be_compared_is_shown_as_a_dash():
    rows = [{"damage": n, "original": None, "damaged": None, "noticed": None} if n == "numbers changed" else
            {"damage": n, "original": 4.0, "damaged": 2.0, "noticed": True} for n in damage.DAMAGES]
    out = damage.summary({"q01": rows, "q02": rows[:1]})                   # q02 was stopped after its first row
    assert "| numbers changed | statements supported | 0 | 0 | - | - |" in out
    assert "| citations removed | citations | 2 | 2 | 2.00 | - |" in out and "| order scrambled | structure | 1 |" in out


@pytest.mark.parametrize("scored", [0, 2])
def test_a_judge_check_stopped_by_the_cap_keeps_what_was_paid_for_and_wipes_nothing(project, monkeypatch, scored):
    import deep_research.__main__ as cli
    folder = config.RUNS / "q01"
    Workspace(folder)
    (folder / "report.md").write_text(REPORT, encoding="utf-8")
    (folder / "run.json").write_text('{"question": "q"}', encoding="utf-8")
    config.RESULTS.mkdir(exist_ok=True)
    saved = config.RESULTS / "judge_check_last.md"
    saved.write_text("the last table", encoding="utf-8")
    left = [scored + 1 if scored else 0]               # the original is scored first

    def rubric(question, report, parts=None):
        if not left[0]:
            raise llm.BudgetExceeded("cap")
        left[0] -= 1
        return fake_scores(4.0 if left[0] == scored else 2.0)
    monkeypatch.setattr(judge, "question_parts", lambda question: ["p"])
    monkeypatch.setattr(judge, "rubric", rubric)
    monkeypatch.setattr(judge, "support", lambda *a, **k: {"supported": 0.7})
    cli.main(["judge-check", "--run", "q01"])
    text, kept = saved.read_text(encoding="utf-8"), config.RESULTS / "judge_check_rows.jsonl"
    if scored:
        assert "stopped before the end" in text and "citations removed" in text and "order scrambled" not in text
        assert [json.loads(x)["damage"] for x in kept.read_text(encoding="utf-8").splitlines()] == list(damage.DAMAGES)[:2]
    else:
        assert text == "the last table" and not kept.exists()


def test_an_empty_list_of_runs_or_systems_takes_none(project, monkeypatch):
    import deep_research.__main__ as cli
    monkeypatch.setattr(damage, "check", lambda *a, **k: pytest.fail("nothing was chosen"))
    monkeypatch.setattr(judge, "rubric", lambda *a, **k: pytest.fail("nothing was chosen"))
    folder = config.RUNS / "q01"
    Workspace(folder)
    (folder / "report.md").write_text(REPORT, encoding="utf-8")
    (folder / "run.json").write_text('{"question": "q"}', encoding="utf-8")
    cli.main(["judge-check", "--run"])
    evals.judge_queries(evals.load_queries(), only=[], log=lambda _: None)
    assert evals.load_queries(ids=[]) == []


def test_damage_over_several_reports_names_where_it_was_missed():
    rows = lambda fall: [{"damage": n, "original": 4.0, "damaged": 4.0 - fall, "noticed": fall >= 0.5} for n in damage.DAMAGES]
    out = damage.summary({"q01": rows(2.0), "q02": rows(0.0)})
    assert "| order scrambled | structure | 2 | 1 | 1.00 | q02 |" in out


def test_every_way_of_writing_a_figure_can_be_changed():
    out = damage.numbers_changed("It cost 1,256.5 in 2021, then 12.5, 3,000 and 7 [2].\n\n## Sources\n\n[2] A. u")
    assert "1,256.5" not in out and "3769.5" in out and "2024" in out and "37.5" in out and "9001" in out and "22 [2]" in out


def test_scoring_failure_questions_without_their_runs_keeps_the_saved_results(project):
    q = {"id": "f01", "use_case": "failure: one exact figure", "question": "How long?", "expect": [["38 km"]]}
    assert "No failure question has been run yet" in evals.check_failures([q])
    config.RESULTS.mkdir(exist_ok=True)
    path = config.RESULTS / "failures.jsonl"
    row = {"id": "f02", "kind": "nothing to find", "right": True, "unknown_citations": [], "cost_usd": 0.03}
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    before = path.read_bytes()
    assert "| nothing to find | 1 | 1 |" in evals.check_failures([q]) and path.read_bytes() == before
    Workspace(config.RUNS / "f01")
    (config.RUNS / "f01" / "report.md").write_text("It is 38 km.", encoding="utf-8")
    assert "| All | 1 | 1 |" in evals.check_failures([q])          # a run that did not end is not counted
    (config.RUNS / "f01" / "run.json").write_text("{}", encoding="utf-8")
    assert "| All | 2 | 2 |" in evals.check_failures([q])          # the new one is added, the saved one stays


def test_a_limit_of_zero_takes_no_questions(project):
    assert evals.load_queries(limit=0) == [] and len(evals.load_queries(limit=2)) == 2 and len(evals.load_queries()) == 3
