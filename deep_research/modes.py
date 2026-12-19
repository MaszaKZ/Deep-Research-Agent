"""What kind of work the agent is doing.

The loop in agent.py is the same for every kind: ask the model for an action, run it, remember
the result. A mode supplies the rest: the prompts, the tools, and any rule that belongs to that
kind of work alone. To give the agent another kind of work, write another class here."""
import json

from . import config, prompts
from .tools import SCHEMAS, write_text


class Mode:
    """No rules of its own: what a new kind of work starts from."""
    plan_prompt = agent_prompt = report_prompt = ""
    notes_cite_sources = False   # refuse a note that cites a source number nobody has read
    repeatable = ()              # actions that may be taken again with the same input

    def __init__(self, agent):
        self.agent = agent
        self.plan_step = None   # the step of the plan the latest action said it serves

    def system(self):
        return self.agent_prompt

    def schemas(self):
        return SCHEMAS

    def take(self, args):
        """Remove from an action's input what is meant for the agent and not for the tool: the web
        tools offer these two in every mode. Returns what the model says it is looking for."""
        self.plan_step = args.pop("plan_step", None)
        return str(args.pop("looking_for", "") or "")

    def not_yet(self, plan, left):
        """Asked when the model wants to finish with `left` steps to go: None to let it, or
        (what to tell it, a line for the log)."""
        return None

    def after(self, action, args, result, refused, ran):
        """The result as the model will read it. `refused` is how many notes were not saved;
        `ran` is False when the action was turned down as a repeat."""
        return result

    def finished(self, body):
        """The written report, checked or changed."""
        return body


class Task(Mode):
    """A task carried out in a folder, with a terminal."""
    plan_prompt, report_prompt = prompts.PLAN_TASK, prompts.TASK_REPORT
    repeatable = ("run_command", "write_file")   # running a program again after changing it is ordinary work

    def system(self):
        from .terminal import SHELL
        return prompts.AGENT_TASK.replace("{shell}", SHELL)

    def schemas(self):
        from .terminal import SCHEMAS as more
        return more + SCHEMAS


class Research(Mode):
    """A question answered from the web, in a report that cites its sources."""
    plan_prompt, agent_prompt, report_prompt = prompts.PLAN, prompts.AGENT, prompts.WRITE
    notes_cite_sources = True

    def __init__(self, agent):
        super().__init__(agent)
        self.reviews = 0             # how many times a "finish" has been sent back by the review
        self.sent_back = 0           # ... and by the count of sources per plan step
        self.searches_in_a_row = 0

    # -- before finishing -------------------------------------------------
    def not_yet(self, plan, left):
        if left <= 3:
            return None
        # First a count: has every plan step had enough sources read for it? The model
        # is not asked whether it has done enough, because it says yes too readily.
        thin = self._thin(plan) if self.sent_back < 3 else []
        if thin:
            self.sent_back += 1  # a model that insists three times is taken at its word
            return (f"Not yet. Fewer than {config.MIN_SOURCES_PER_STEP} sources have been read for these steps of "
                    "the plan:\n" + "\n".join(f"- {n}. {plan[n - 1]['title']}" for n in thin) +
                    "\nRead more sources for them (name the plan step when you fetch), then finish.",
                    f"plan steps {thin} need more sources")
        # Then, once, have the notes checked against the plan, while there are still
        # steps to act on what the check finds.
        gaps = self._gaps(plan) if self.reviews < config.FINISH_REVIEWS else []
        if gaps:
            self.reviews += 1
            return ("Not yet. A review of your notes against the plan found these gaps:\n"
                    + "\n".join(f"- {g}" for g in gaps) +
                    "\nLook into them with the steps you have left, then finish.", f"{len(gaps)} gaps")
        return None

    def _thin(self, plan):
        """The plan steps (numbers from 1) that have too few sources read for them so far."""
        count = {n: 0 for n in range(1, len(plan) + 1)}
        for s in self.agent.ws.sources:
            for n in s.get("plan_steps", []):
                if n in count:
                    count[n] += 1
        return [n for n, c in count.items() if c < config.MIN_SOURCES_PER_STEP]

    def _gaps(self, plan):
        """What a review of the notes against the plan says is still missing; [] if nothing or if it cannot be asked."""
        a = self.agent
        try:
            out = a.chat_json(prompts.REVIEW, a.material(plan, "(not shown)"), model=config.AGENT_MODEL)
        except Exception:
            return []
        gaps = out.get("gaps") if out.get("ready") is False else []
        return [str(g).strip() for g in (gaps if isinstance(gaps, list) else []) if str(g).strip()][:4]

    # -- after an action --------------------------------------------------
    def after(self, action, args, result, refused, ran):
        if action == "web_fetch" and ran:  # remember which plan step each page was read for
            self._tag(args)
        if refused:
            # Not repeated here: a note written before its page was read is a guess, and text
            # in the history is material the report is written from.
            result += (f"\n\n{refused} of your notes {'was' if refused == 1 else 'were'} not "
                       "saved: they cite a source number that did not exist when you wrote them. A page "
                       "gets its number when it is fetched, so write a note about a page in the step "
                       "after you have read it, from what it says.")
        if action == "web_search" and result.startswith("Results for"):
            self.searches_in_a_row += 1          # a search that showed results and was not followed up
        elif action != "web_search" and ("[source " in result or "appears on" in result):
            self.searches_in_a_row = 0           # something was read
        if (config.SEARCH_STREAK and action == "web_search" and result.startswith("Results for")
                and self.searches_in_a_row >= config.SEARCH_STREAK):
            # counted, not judged: a run of searches gathers titles and snippets, not evidence
            result += (f"\n\nThat is {self.searches_in_a_row} searches in a row without reading a page. "
                       "A snippet is not evidence. Fetch the most promising results you have been "
                       "shown before you search again.")
        return result

    def _tag(self, args):
        try:
            number = int(self.plan_step)
        except (TypeError, ValueError):
            return
        ws = self.agent.ws
        for url in args.get("urls") if isinstance(args.get("urls"), list) else [args.get("url")]:
            source = ws.source(url.strip()) if isinstance(url, str) else None
            if source:
                ws.tag(source, number)

    # -- after writing ----------------------------------------------------
    def finished(self, body):
        """Keep the draft, then check its cited lines against the sources they cite."""
        if not config.CHECK_REPORT:
            return body
        from .agent import source_list
        from .verify import check_report
        a = self.agent
        write_text(a.ws.path / "report_draft.md", body + source_list(body, a.ws.sources))
        try:
            checked, record = check_report(body, a.ws, a.chat_json, a.log)
        except Exception as e:  # the check is an improvement, never a reason to lose the report
            a.log(f"  report check failed: {e.__class__.__name__}")
            return body
        write_text(a.ws.path / "revisions.json", json.dumps(record, ensure_ascii=False, indent=1))
        a.checked = {k: record[k] for k in ("cited_lines", "rewritten", "removed", "not_checked")}
        return checked
