"""The terminal: the tools that let the agent work on a computer, not only read the web.

run_command runs one shell command in a working folder, after the permission
rules (permissions.py) and, where they say so, the person have allowed it.
write_file puts a file in that folder, which is how the agent writes a program
before running it.

Output is treated the way fetched pages are: the whole of it is saved to a
file, and the model is shown the start and the end with the file's name, so it
can search the rest with a command instead of having it pushed into the prompt.
"""
import os
import signal
import subprocess
import sys
from pathlib import Path

from . import config, permissions
from .tools import _COMMON_TASK, _schema, write_text

SHELL = "Windows cmd.exe" if os.name == "nt" else "sh"

SCHEMAS = [
    _schema("run_command", "Run one shell command in the working folder and get its output. Some commands "
                           "need the person's approval first, and some are refused.",
            {"command": {"type": "string", "description": "One command line. No line breaks."}},
            ["command"], common=_COMMON_TASK),
    _schema("write_file", "Create or replace a text file in the working folder, for example a program to run.",
            {"path": {"type": "string", "description": "A path inside the working folder, like analyse.py."},
             "content": {"type": "string", "description": "The whole text of the file."}},
            ["path", "content"], common=_COMMON_TASK),
]

DESCRIPTIONS = {
    "run_command": 'Run one shell command in the working folder. Input: {"command": "..."}.',
    "write_file": 'Write a text file in the working folder. Input: {"path": "name.py", "content": "..."}.',
}


def _text(raw):
    """Command output as text. Programs told to write UTF-8 do; the shell's own commands
    write in the console's code page."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("oem" if os.name == "nt" else "latin-1", "replace")
    return text.replace("\r\n", "\n")


def never(command, why):
    """The approver when nobody is there to ask."""
    return "no"


class Terminal:
    def __init__(self, workdir, approve=never, allowed=(), run=None):
        """`approve(command, why)` answers "yes", "no" or "always" (always: for that program
        from now on). `allowed` names programs approved in advance."""
        self.workdir = Path(workdir).resolve()
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.outputs = self.workdir / ".agent"
        self.approve = approve
        self.allowed = {a.lower() for a in allowed}
        self.written = set()   # files this run created, which it may replace without asking
        self.log = []          # every command proposed, and what became of it
        self._run = run or self._subprocess
        self._count = 0

    # -- run_command ------------------------------------------------------
    def run_command(self, command):
        decision, why, program = permissions.classify_full(command, self.workdir, self.allowed, own=self.written)
        entry = {"command": command, "decision": decision, "why": why}
        self.log.append(entry)
        if decision == permissions.DENY:
            return (f"Refused: {why}. This is a rule of the environment, not a fault in your command. "
                    "Do not look for another way to do the same thing; take a different approach, or "
                    "finish and report what could not be done.")
        if decision == permissions.ASK:
            answer = str(self.approve(command, why)).strip().lower()
            entry["answer"] = answer
            if answer == "always":
                # for the program the question was about, and only where the question was "may it run"
                if program and why.startswith("it runs"):
                    self.allowed.add(program)
            elif answer != "yes":
                return (f"Not run: the person did not approve this command ({why}). Take a different "
                        "approach that does not need it, or finish and report what could not be done.")
        code, output = self._run(command)
        entry["exit_code"] = code
        self._count += 1
        self.outputs.mkdir(exist_ok=True)
        name = f"out-{self._count:03d}.txt"
        write_text(self.outputs / name, output)
        head = "The command timed out and was stopped." if code is None else f"Exit code {code}."
        if not output.strip():
            return f"{head} It printed nothing."
        limit = config.COMMAND_CHARS
        if len(output) <= limit:
            return f"{head} Output:\n{output}"
        first, last = output[: limit * 2 // 3], output[-(limit // 3):]
        return (f"{head} The output is {len(output)} characters; its start and end are shown. All of it is "
                f"in the file .agent/{name}, which you can search with a command.\n{first}\n"
                f"[... {len(output) - len(first) - len(last)} characters left out ...]\n{last}")

    def _subprocess(self, command):
        env = permissions.scrubbed_env()
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        proc = subprocess.Popen(command, shell=True, cwd=self.workdir, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **extra)
        try:
            raw, _ = proc.communicate(timeout=config.COMMAND_SECONDS)
            return proc.returncode, _text(raw)
        except subprocess.TimeoutExpired:
            if os.name == "nt":  # the shell's children too
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            else:
                os.killpg(proc.pid, signal.SIGKILL)
            raw, _ = proc.communicate()
            return None, _text(raw)

    # -- write_file -------------------------------------------------------
    def write_file(self, path, content):
        if not isinstance(path, str) or not path.strip() or not isinstance(content, str):
            raise ValueError("path and content must be text")
        if permissions.outside(path, self.workdir) or Path(path).is_absolute() or permissions.SECRET_PATH.search(path):
            return f"Refused: {path} is not a path inside the working folder. Give a path like results/summary.py."
        if len(content) > config.WRITE_CHARS:
            return f"Refused: the file would be {len(content)} characters; the limit is {config.WRITE_CHARS}."
        target = (self.workdir / path).resolve()
        if self.outputs in target.parents:
            return "Refused: .agent/ holds saved command output and is not written to."
        if target.exists() and target not in self.written:
            why = f"it replaces {path}, a file that was here before the agent started"
            answer = str(self.approve(f"write_file {path}", why)).strip().lower()
            self.log.append({"command": f"write_file {path}", "decision": permissions.ASK, "why": why, "answer": answer})
            if answer not in ("yes", "always"):
                return f"Not written: the person did not approve replacing {path}. Use a new file name."
        target.parent.mkdir(parents=True, exist_ok=True)
        write_text(target, content)
        self.written.add(target)
        return f"Wrote {path} ({len(content)} characters, {content.count(chr(10)) + 1} lines)."
