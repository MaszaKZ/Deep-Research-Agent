"""The agent: plan, then a loop of (ask the model, run its action, remember), then write.

The loop knows nothing about research: the prompts, tools and rules of a kind of work are in
modes.py. It ends when the model answers "finish", at the step cap, at the spending cap, or when
the model cannot be reached. Whichever ends it, a report is written: by the model from what was
gathered, or, if the model cannot be called at all, as the gathered notes themselves."""
import hashlib
import json
from datetime import date

from . import check, config, llm, prompts
from .judge import INCOMPLETE, _passages
from .memory import Memory, cited_ids, llm_summarizer
from .modes import Research, Task
from .tools import Tools, write_text


class Agent:
    def __init__(self, question, workspace, tools=None, chat_json=llm.chat_json,
                 chat_text=llm.chat_text, chat_action=None, max_steps=None, log=print, terminal=None,
                 mode=None, mcp=None):
        """`mode` is a class from modes.py; by default Task with a `terminal` and Research without.
        `mcp` is an mcp_client.MCPTools: its servers' tools are offered beside the agent's own."""
        self.question = question
        self.ws = workspace
        self.tools = tools or Tools(workspace, reader=self._read if config.USE_READER else None,
                                    terminal=terminal)
        if terminal is not None and self.tools.terminal is None:
            self.tools.terminal = terminal
        self.mcp = mcp
        self.mode = (mode or (Research if terminal is None else Task))(self)
        self.schemas = self.mode.schemas() + (mcp.schemas if mcp else [])
        self._purpose = ""  # why the model is taking its current action; the reader is told
        self.chat_json = chat_json
        self.chat_text = chat_text
        # How the loop asks for the next action: {"action", "input", "reason", "notes"}.
        # By default the tools are declared to the API and the model calls one. A caller
        # that supplies its own chat_json (the tests do) gets asked through that instead.
        if chat_action is None:
            chat_action = llm.chat_action if chat_json is llm.chat_json else \
                (lambda system, user, tools, model=None: chat_json(system, user, model=model))
        self.chat_action = chat_action
        self.max_steps = max_steps or config.MAX_STEPS
        self.memory = Memory(workspace, llm_summarizer(chat_text))
        self.log = log
        self.stopped = None      # why the loop ended
        self.write_error = None  # why the model did not write the report, if it did not
        self.report_cut = False  # the report was cut off at the model's output limit
        self.checked = None      # what the check of the report against its sources did, in numbers
        self.digests_cut = 0     # digests thrown away because the reader was cut off
        self.notes_refused = 0   # notes not saved because they cited a source that did not exist

    # -- planning ---------------------------------------------------------
    def make_plan(self, previous=None, feedback=None):
        user = f"Question: {self.question}\nToday's date: {date.today().isoformat()}"
        if previous and feedback:
            user += (f"\n\nYour earlier plan:\n{format_plan(previous)}\n\n"
                     f"The person asking wants it changed: {feedback}")
        steps = self.chat_json(self.mode.plan_prompt, user, model=config.AGENT_MODEL).get("steps")
        plan = [{"title": str(s.get("title", "")), "detail": str(s.get("detail", ""))}
                for s in (steps if isinstance(steps, list) else []) if isinstance(s, dict)]
        write_text(self.ws.path / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
        return plan

    # -- the loop ---------------------------------------------------------
    def material(self, plan, history):
        """What the model is shown, ordered by how often it changes. A provider's prompt cache
        reuses a prompt only up to the first character that differs from an earlier one. The
        history mostly grows at its end, so it comes before the notes and sources, which grow
        too and would otherwise make everything after them new at almost every step."""
        sources = "\n".join(f"[{s['id']}] {s['title']} - {s['url']}" for s in self.ws.sources) or "(none)"
        notes = "\n".join(f"- {n}" for n in self.memory.notes) or "(none)"
        return (f"Question: {self.question}\nToday's date: {date.today().isoformat()}\n\n"
                f"Plan:\n{format_plan(plan)}\n\nHistory:\n{history}\n\n"
                f"Your notes:\n{notes}\n\nSources read:\n{sources}")

    def work(self, plan):
        """Take steps until something ends the loop; returns what did."""
        system = self.mode.system()
        self.stopped = "step cap"
        out_of_room = 0   # replies in a row that were all thinking and no action
        for step in range(1, self.max_steps + 1):
            left = self.max_steps - step + 1
            try:
                user = (self.material(plan, self.memory.render()) +
                        f"\n\nThis is step {step}. You have {left} step{'s' if left != 1 else ''} left; "
                        "finish before they run out.")
                reply = self.chat_action(system, user, self.schemas, model=config.AGENT_MODEL)
                out_of_room = 0
            except llm.BudgetExceeded:
                self.stopped = "spending cap"
                break
            except llm.OutOfRoom as e:  # one such reply costs a step; two in a row end the loop
                out_of_room += 1
                if out_of_room == 2:
                    self.stopped = f"model error ({str(e)[:80]})"
                    break
                self.memory.add("", "invalid", {}, "Your reply ran out of room before it chose an action. "
                                                   "Think briefly, then call one tool.")
                continue
            except RuntimeError as e:  # the model could not be reached; write up what there is
                self.stopped = f"model error ({str(e)[:80]})"
                break
            except ValueError as e:  # the reply was not JSON
                self.memory.add("", "invalid", {}, f"Your reply could not be read as JSON ({e}). "
                                                   "Reply with one JSON object in the stated format.")
                continue
            refused = self.memory.note(reply.get("notes"), strict=self.mode.notes_cite_sources)
            self.notes_refused += len(refused)
            action, args = str(reply.get("action", "")), reply.get("input") or {}
            if not isinstance(args, dict):
                args = {}
            # Offered with a fetch for the reader of the page, and not an input of the tool itself.
            looking_for = str(args.pop("looking_for", "") or "")
            reason = str(reply.get("reason") or looking_for)
            if action == "finish":
                self.stopped = "finished"
                break
            self._purpose = looking_for or reason
            result = self.mode.after(action, self._act(action, args), len(refused))
            if reply.get("dropped"):
                result += f"\n\n(You called {reply['dropped'] + 1} tools at once. Only this one was run.)"
            content = args.get("content") if action == "write_file" else None
            if isinstance(content, str) and len(content) > 3000:  # the file holds it; the history need not
                args = {**args, "content": content[:3000] + f"\n[... {len(content) - 3000} more characters, in the file]"}
            self.memory.add(reason, action, args, result)
            self.log(f"  {step:>2}. {action} {json.dumps(args, ensure_ascii=False, default=str)[:100]}")
        return self.stopped

    def _act(self, action, args):
        """Run an action and return its result as text."""
        outside = self.mcp is not None and action in self.mcp.names
        may_repeat = action in self.mode.repeatable or (outside and not self.mcp.only_reads(action))
        earlier = None if may_repeat else self.memory.repeated(action, args)
        if earlier:
            return f"You already did exactly this at step {earlier.n}. Do something different, or finish."
        if not outside:
            return self.tools.call(action, args)
        ok, text = self.mcp.call(action, args)
        if not ok:
            return text
        # Kept as a numbered source, like a fetched page: it can be cited, checked and searched.
        # Its address is in every later prompt, so a long input is cut there and told apart by a hash.
        # A tool that changes something can answer the same call differently: each call is a source.
        given = json.dumps(args, ensure_ascii=False, sort_keys=True)
        if len(given) > 200:
            given = f"{given[:200]}... #{hashlib.sha256(given.encode('utf-8', 'replace')).hexdigest()[:8]}"
        if may_repeat:
            given += f" (step {len(self.memory.steps) + 1})"
        source = self.ws.add_source(f"mcp:{action} {given}", action, text)
        shown = text[: config.PAGE_CHARS]
        more = (f"\n[... {len(text) - len(shown)} more characters; find_in_page searches all of it]"
                if len(text) > len(shown) else "")
        return f"[source {source['id']}] {action}\n{shown}{more}"

    def _read(self, title, text):
        """Digest of a fetched document, by the summary model, with this question in mind."""
        part, longer = reader_view(text, f"{self.question} {self._purpose}"), ""
        if len(text) > config.READER_CHARS:
            longer = (f" (the document is {len(text)} characters; this is its opening and the passages "
                      "nearest the question, separated by [...]; say nothing about parts you were not shown)")
        user = (f"Question: {self.question}\nWhy this page was opened: {self._purpose}\n\n"
                f"Length of the digest: at most {digest_words(part)} words.\n"
                f"Page title: {title}\nPage text{longer}:\n{part}")
        llm.usage.last_finish = None
        try:
            digest = self.chat_text(prompts.READ, user, model=config.SUMMARY_MODEL, max_tokens=config.READER_TOKENS)
        except llm.OutOfRoom:
            self.digests_cut += 1
            raise
        if llm.usage.last_finish == "length":
            # Cut off even with twice the room. Half a digest reads like a whole one, so it is
            # not used: the fetch shows the page's own text instead.
            self.digests_cut += 1
            raise RuntimeError("the digest was cut off")
        return digest

    # -- writing ----------------------------------------------------------
    def write(self, plan):
        # Writing is the point of the run, so it is allowed even at the spending cap.
        limit, llm.usage.limit = llm.usage.limit, None
        try:
            try:
                history = self.memory.render()
            except Exception:  # a summary could not be made; write from what is already in hand
                history = self.memory.render_without_new_summaries()
            llm.usage.last_finish = None
            ask = dict(model=config.AGENT_MODEL, max_tokens=config.REPORT_TOKENS)
            try:
                body = self.chat_text(self.mode.report_prompt, self.material(plan, history), **ask).strip()
            except llm.OutOfRoom:   # it thought until its room was gone, twice: once more, thinking less
                body = self.chat_text(self.mode.report_prompt, self.material(plan, history), **ask, effort="low").strip()
            if llm.usage.last_finish == "length":  # still cut after a second try with more room
                self.report_cut = True
                body += "\n\n" + INCOMPLETE
        except Exception as e:
            self.write_error = f"{e.__class__.__name__}: {str(e)[:200]}"
            notes = "\n".join(f"- {n}" for n in self.memory.notes) or "(no notes were saved)"
            body = (f"# {self.question}\n\nThe model could not be reached to write this report "
                    f"({self.write_error}). These are the notes gathered so far.\n\n{notes}")
        finally:
            llm.usage.limit = limit
        if config.CHECK_REPORT and self.mode.checks_report and not self.write_error:
            body = self._check(body)
        report = body + source_list(body, self.ws.sources)
        write_text(self.ws.path / "report.md", report)
        return report

    def _check(self, body):
        """The report with its cited lines checked against the pages. The draft and every change are
        kept beside it. The check has a spending cap of its own, so that a run that used up its
        research money is checked too."""
        write_text(self.ws.path / "draft.md", body)
        limit, before = llm.usage.limit, llm.usage.cost
        llm.usage.limit = before + config.CHECK_USD
        try:
            body, record = check.check_report(body, self.ws, self.chat_json)
        except Exception as e:   # the draft is still a report
            self.checked = {"error": f"{e.__class__.__name__}: {str(e)[:200]}"}
            return body
        finally:
            llm.usage.limit = limit
        write_text(self.ws.path / "check.json", json.dumps(record, ensure_ascii=False, indent=1))
        self.checked = {"cited_lines": record["cited_lines"], "changed": len(record["changed"]),
                        "not_checked": record["not_checked"], "cost_usd": round(llm.usage.cost - before, 4)}
        self.log(f"  checked {record['cited_lines']} cited lines against their sources: "
                 f"{len(record['changed'])} corrected" +
                 (f", {record['not_checked']} not checked" if record["not_checked"] else ""))
        return body

    def run(self, plan=None):
        plan = plan or self.make_plan()
        self.work(plan)
        return self.write(plan)


def digest_words(shown):
    """How long the digest of this much text may be."""
    least, most = config.DIGEST_WORDS
    return min(most, max(least, len(shown) // config.DIGEST_CHARS_PER_WORD))


def reader_view(text, about):
    """What the reader is shown of a document: all of it if it fits, otherwise its opening and
    the passages that share most with the question, in place of a cut after the first part."""
    limit = config.READER_CHARS
    if len(text) <= limit:
        return text
    head, size = text[: limit // 2], 2000
    picked = _passages(text[len(head):], about, size=size, top=max(1, (limit - len(head)) // size))
    return head + "\n[...]\n" + "\n[...]\n".join(picked)


def format_plan(plan):
    return "\n".join(f"{i}. {s['title']}: {s['detail']}" for i, s in enumerate(plan, 1))


def source_list(body, sources):
    """The Sources section: the sources the report cites, by number."""
    by_id = {s["id"]: s for s in sources}
    lines = [f"[{i}] {by_id[i]['title']}. {by_id[i]['url']}" for i in cited_ids(body) if i in by_id]
    return "\n\n## Sources\n\n" + "\n\n".join(lines) if lines else ""
