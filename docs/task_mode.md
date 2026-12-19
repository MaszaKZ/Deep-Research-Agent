# Task mode: a terminal, with permission control

With a terminal the same loop becomes an agent that works in a folder on the computer:

```
python -m deep_research task "what to do" --dir FOLDER [--allow python]
```

It gains two tools, `run_command` and `write_file`, beside the web tools. Every command the
model proposes is judged before it runs (`deep_research/permissions.py`):

| Decision | What falls under it | What happens |
|---|---|---|
| allow | commands that only read, on paths inside the working folder (`dir`, `type`, `findstr`, `git status` ...) | runs at once |
| ask | everything else, which includes running a program, installing a package and deleting a file | you see the command and the reason, and answer yes, no, or always for that program |
| refuse | changing anything outside the folder, administrator rights, the network from the shell, another shell inside the command, reading secrets, sweeping deletes | never runs; the agent is told no and told not to try another route |

`--allow python` approves a program in advance. That covers running its files (`python
analyse.py`), not code or a module given on the command line (`python -c ...`), and it is still
held to the refuse rules. Writing over a file that was in the folder before the agent started
asks first. With nobody at the keyboard, a command that needs approval is not run.

A command is read the way the shell that will run it reads it. On Windows that means only
double quotes quote, `;` `,` and `=` count as spaces, and the `^` escape is refused, because an
earlier version that read Windows command lines by POSIX rules let through commands hidden
inside single quotes.

Commands run in the working folder with an environment that has had every variable whose name
suggests a secret taken out (the API key among them). Output is saved whole to
`.agent/out-NNN.txt` in the folder, and the model is shown its start and end. A command is
stopped after 60 seconds.

This is a filter on the text of a command, not a sandbox, and it has been wrong before. A
program you approve can do whatever your account can do, and a way of spelling a command that
the filter does not know will get past it. Use it on a folder you can afford to lose, not as
the only thing between an agent and your files. What the filter gives is that nothing runs unseen and the common ways of
doing damage are stopped before you are asked.

`examples/store_sales/` holds a small task for trying it: `make_data.py` writes a sales table
with known answers (kept out of the working folder), and `task.txt` is the task.
