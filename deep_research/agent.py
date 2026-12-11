"""The agent: plan, then a loop of (ask the model, run its action, remember), then write.

The loop ends when the model answers "finish", at the step cap, at the
spending cap, or when the model cannot be reached. Whichever ends it, a report
is written: by the model from what was gathered, or, if the model cannot be
called at all, as the gathered notes themselves."""
import json
from datetime import date

from . import config, llm, prompts
from .memory import Memory, cited_ids, llm_summarizer
from .tools import SCHEMAS, Tools, write_text
from .judge import INCOMPLETE, _passages
from .verify import check_report


class Agent:
    def __init__(self, question, workspace, tools=None, chat_json=llm.chat_json,
                 chat_text=llm.chat_text, chat_action=None, max_steps=None, log=print, terminal=None):
        """With a `terminal` the agent is in task mode: it works in a folder with commands,
        and the rules that belong to web research (sources per plan step, citations) are off."""
        self.question = question
        self.ws = workspace
        self.terminal = terminal
        self.tools = tools or Tools(workspace, reader=self._read if config.USE_READER else None,
                                    terminal=terminal)
        if terminal is not None and self.tools.terminal is None:
            self.tools.terminal = terminal
        self.schemas = SCHEMAS if terminal is None else terminal_schemas() + SCHEMAS
        self._reason = ""   # why the model is taking its current action; the reader is told
        self.reviews = 0    # how many times a "finish" has been sent back by the review
        self.sent_back = 0  # ... and by the count of sources per plan step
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
        self.checked = None      # what the check of the draft against its sources changed
        self.report_cut = False  # the report was cut off at the model's output limit
        self.searches_in_a_row = 0
        self.digests_cut = 0     # digests thrown away because the reader was cut off
        self.notes_refused = 0   # notes not saved because they cited a source that did not exist

    # -- planning ---------------------------------------------------------
    def make_plan(self, previous=None, feedback=None):
        user = f"Question: {self.question}\nToday's date: {date.today().isoformat()}"
        if previous and feedback:
            user += (f"\n\nYour earlier plan:\n{format_plan(previous)}\n\n"
                     f"The person asking wants it changed: {feedback}")
        system = prompts.PLAN if self.terminal is None else prompts.PLAN_TASK
        steps = self.chat_json(system, user, model=config.AGENT_MODEL).get("steps")
        plan = [{"title": str(s.get("title", "")), "detail": str(s.get("detail", ""))}
                for s in (steps if isinstance(steps, list) else []) if isinstance(s, dict)]
        write_text(self.ws.path / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
        return plan

    # -- helpers the loop calls on -----------------------------------------
    def _read(self, title, text):
        """Digest of a fetched document, by the summary model, with this question in mind."""
        part, longer = reader_view(text, f"{self.question} {self._reason}"), ""
        if len(text) > config.READER_CHARS:
            longer = (f" (the document is {len(text)} characters; this is its opening and the passages "
                      "nearest the question, separated by [...]; say nothing about parts you were not shown)")
        user = (f"Research question: {self.question}\nWhy the researcher opened this page: {self._reason}\n\n"
                f"Page title: {title}\nPage text{longer}:\n{part}")
        llm.usage.last_finish = None
        digest = self.chat_text(prompts.READ, user, model=config.SUMMARY_MODEL, max_tokens=config.READER_TOKENS)
        if llm.usage.last_finish == "length":
            # Cut off even with twice the room. Half a digest reads like a whole one, so it is
            # not used: the fetch shows the page's own text instead.
            self.digests_cut += 1
            raise RuntimeError("the digest was cut off")
        return digest

    def _gaps(self, plan):
        """What a review of the notes against the plan says is still missing; [] if nothing or if it cannot be asked."""
        try:
            out = self.chat_json(prompts.REVIEW, self._material(plan, "(not shown)"), model=config.AGENT_MODEL)
        except Exception:
            return []
        gaps = out.get("gaps") if out.get("ready") is False else []
        return [str(g).strip() for g in (gaps if isinstance(gaps, list) else []) if str(g).strip()][:4]

    def _thin(self, plan):
        """The plan steps (numbers from 1) that have too few sources read for them so far."""
        count = {n: 0 for n in range(1, len(plan) + 1)}
        for s in self.ws.sources:
            for n in s.get("plan_steps", []):
                if n in count:
                    count[n] += 1
        return [n for n, c in count.items() if c < config.MIN_SOURCES_PER_STEP]

    # -- the loop ---------------------------------------------------------
    def _material(self, plan, history):
        sources = "\n".join(f"[{s['id']}] {s['title']} - {s['url']}" for s in self.ws.sources) or "(none)"
        notes = "\n".join(f"- {n}" for n in self.memory.notes) or "(none)"
        return (f"Question: {self.question}\nToday's date: {date.today().isoformat()}\n\n"
                f"Research plan:\n{format_plan(plan)}\n\nYour notes:\n{notes}\n\n"
                f"Sources read:\n{sources}\n\nHistory:\n{history}")

    def research(self, plan):
        task = self.terminal is not None
        system = prompts.AGENT_TASK.replace("{shell}", shell_name()) if task else prompts.AGENT
        self.stopped = "step cap"
        for step in range(1, self.max_steps + 1):
            left = self.max_steps - step + 1
            try:
                user = (self._material(plan, self.memory.render()) +
                        f"\n\nThis is step {step}. You have {left} step{'s' if left != 1 else ''} left; "
                        "finish before they run out.")
                reply = self.chat_action(system, user, self.schemas, model=config.AGENT_MODEL)
            except llm.BudgetExceeded:
                self.stopped = "spending cap"
                break
            except RuntimeError as e:  # the model could not be reached; write up what there is
                self.stopped = f"model error ({str(e)[:80]})"
                break
            except ValueError as e:  # the reply was not JSON
                self.memory.add("", "invalid", {}, f"Your reply could not be read as JSON ({e}). "
                                                   "Reply with one JSON object in the stated format.")
                continue
            refused = self.memory.note(reply.get("notes"), strict=self.terminal is None)
            self.notes_refused += len(refused)
            action, args = str(reply.get("action", "")), reply.get("input") or {}
            if not isinstance(args, dict):
                args = {}
            reason = str(reply.get("reason", ""))
            plan_step = args.pop("plan_step", None)
            if action == "finish":
                # First a count: has every plan step had enough sources read for it? The model
                # is not asked whether it has done enough, because it says yes too readily.
                thin = self._thin(plan) if left > 3 and self.sent_back < 3 and not task else []
                if thin:
                    self.sent_back += 1  # a model that insists three times is taken at its word
                    self.memory.add(reason, "finish", {}, "Not yet. Fewer than "
                                    f"{config.MIN_SOURCES_PER_STEP} sources have been read for these steps of "
                                    "the plan:\n" + "\n".join(f"- {n}. {plan[n - 1]['title']}" for n in thin) +
                                    "\nRead more sources for them (name the plan step when you fetch), then finish.")
                    self.log(f"  {step:>2}. finish sent back: plan steps {thin} need more sources")
                    continue
                # Then, once, have the notes checked against the plan, while there are still
                # steps to act on what the check finds.
                gaps = self._gaps(plan) if self.reviews < config.FINISH_REVIEWS and left > 3 and not task else []
                if gaps:
                    self.reviews += 1
                    self.memory.add(reason, "finish", {}, "Not yet. A review of your notes against the plan "
                                    "found these gaps:\n" + "\n".join(f"- {g}" for g in gaps) +
                                    "\nLook into them with the steps you have left, then finish.")
                    self.log(f"  {step:>2}. finish sent back: {len(gaps)} gaps")
                    continue
                self.stopped = "finished"
                break
            self._reason = reason
            # Running a program again after changing it is ordinary work, not a loop.
            earlier = None if action in ("run_command", "write_file") else self.memory.repeated(action, args)
            if earlier:
                result = (f"You already did exactly this at step {earlier.n}. "
                          "Do something different, or finish.")
            else:
                result = self.tools.call(action, args)
                if action == "web_fetch":  # remember which plan step each page was read for
                    try:
                        number = int(plan_step)
                    except (TypeError, ValueError):
                        number = None
                    urls = args.get("urls") if isinstance(args.get("urls"), list) else [args.get("url")]
                    for url in urls:
                        source = self.ws.source(url.strip()) if isinstance(url, str) else None
                        if source and number is not None:
                            self.ws.tag(source, number)
            if refused:
                # Not repeated here: a note written before its page was read is a guess, and text
                # in the history is material the report is written from.
                result += (f"\n\n{len(refused)} of your notes {'was' if len(refused) == 1 else 'were'} not "
                           "saved: they cite a source number that did not exist when you wrote them. A page "
                           "gets its number when it is fetched, so write a note about a page in the step "
                           "after you have read it, from what it says.")
            if action == "web_search" and result.startswith("Results for"):
                self.searches_in_a_row += 1          # a search that showed results and was not followed up
            elif action in ("web_fetch", "find_in_page") and ("[source " in result or "appears on" in result):
                self.searches_in_a_row = 0           # a page was read
            if (config.SEARCH_STREAK and action == "web_search" and result.startswith("Results for")
                    and self.searches_in_a_row >= config.SEARCH_STREAK):
                # counted, not judged: a run of searches gathers titles and snippets, not evidence
                result += (f"\n\nThat is {self.searches_in_a_row} searches in a row without reading a page. "
                           "A snippet is not evidence. Fetch the most promising results you have been "
                           "shown before you search again.")
            content = args.get("content") if action == "write_file" else None
            if isinstance(content, str) and len(content) > 3000:  # the file holds it; the history need not
                args = {**args, "content": content[:3000] + f"\n[... {len(content) - 3000} more characters, in the file]"}
            self.memory.add(reason, action, args, result)
            self.log(f"  {step:>2}. {action} {json.dumps(args, ensure_ascii=False, default=str)[:100]}")
        return self.stopped

    # -- writing ----------------------------------------------------------
    def write(self, plan):
        # Writing is the point of the run, so it is allowed even at the spending cap.
        limit, llm.usage.limit = llm.usage.limit, None
        try:
            try:
                history = self.memory.render()
            except Exception:  # a summary could not be made; write from what is already in hand
                history = self.memory.render_without_new_summaries()
            system = prompts.WRITE if self.terminal is None else prompts.TASK_REPORT
            llm.usage.last_finish = None
            body = self.chat_text(system, self._material(plan, history), model=config.AGENT_MODEL,
                                  max_tokens=config.REPORT_TOKENS).strip()
            if llm.usage.last_finish == "length":  # still cut after a second try with more room
                self.report_cut = True
                body += "\n\n" + INCOMPLETE
            if config.CHECK_REPORT and self.terminal is None:
                llm.usage.limit = limit     # the cap is lifted for writing the report, not for checking it
                body = self.check(body)
        except Exception as e:
            self.write_error = f"{e.__class__.__name__}: {str(e)[:200]}"
            notes = "\n".join(f"- {n}" for n in self.memory.notes) or "(no notes were saved)"
            body = (f"# {self.question}\n\nThe model could not be reached to write this report "
                    f"({self.write_error}). These are the notes the research gathered.\n\n{notes}")
        finally:
            llm.usage.limit = limit
        report = body + source_list(body, self.ws.sources)
        write_text(self.ws.path / "report.md", report)
        return report

    def check(self, body):
        """Keep the draft, then check its cited lines against the sources they cite."""
        write_text(self.ws.path / "report_draft.md", body + source_list(body, self.ws.sources))
        try:
            checked, record = check_report(body, self.ws, self.chat_json, self.log)
        except Exception as e:  # the check is an improvement, never a reason to lose the report
            self.log(f"  report check failed: {e.__class__.__name__}")
            return body
        write_text(self.ws.path / "revisions.json", json.dumps(record, ensure_ascii=False, indent=1))
        self.checked = {k: record[k] for k in ("cited_lines", "rewritten", "removed", "not_checked")}
        return checked

    def run(self, plan=None):
        plan = plan or self.make_plan()
        self.research(plan)
        return self.write(plan)


def terminal_schemas():
    from .terminal import SCHEMAS as more
    return more


def shell_name():
    from .terminal import SHELL
    return SHELL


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
