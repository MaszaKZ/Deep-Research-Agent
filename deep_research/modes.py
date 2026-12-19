"""What kind of work the agent is doing.

The loop in agent.py is the same for every kind: ask the model for an action, run it, remember
the result. A mode supplies the rest: the prompts, the tools, and any rule that belongs to that
kind of work alone. To give the agent another kind of work, write another class here."""
from . import config, prompts
from .tools import SCHEMAS


class Mode:
    """No rules of its own: what a new kind of work starts from."""
    plan_prompt = agent_prompt = report_prompt = ""
    checks_report = False        # check the report's cited lines against their sources (check.py)
    notes_cite_sources = False   # refuse a note that cites a source number nobody has read
    repeatable = ()              # actions that may be taken again with the same input

    def __init__(self, agent):
        self.agent = agent

    def system(self):
        return self.agent_prompt

    def schemas(self):
        return SCHEMAS

    def after(self, action, result, refused):
        """The result as the model will read it. `refused` is how many notes were not saved."""
        return result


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
    notes_cite_sources = checks_report = True

    def __init__(self, agent):
        super().__init__(agent)
        self.searches_in_a_row = 0

    def after(self, action, result, refused):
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
