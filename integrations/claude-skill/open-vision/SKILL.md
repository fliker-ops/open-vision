---
name: open-vision
description: Use Open Vision, the user's local assistant, to act on their own computer - see their screen, create and run files in their Vision workspace, install packages after asking, check system status, and manage their notes, tasks and habits. Use when the user says "Vision", asks about what is on their screen, or wants something built, run or changed on their machine.
---

# Open Vision

Open Vision runs on the user's computer and exposes its tools to Claude through an MCP
server named `open-vision` (started with `vision mcp`). With this skill, Claude decides
*when* to reach for those tools and *how* to use them safely.

## Check the connection first

If no `open-vision` tools (e.g. `screenshot`, `write_file`, `calculate`) are available,
tell the user to connect Vision once, then restart Claude:

```bash
pip install "open-vision-ai[all] @ git+https://github.com/fliker-ops/open-vision"
vision connect-claude        # prints the exact command / JSON for their machine
```

- Claude Code: `claude mcp add open-vision -- vision mcp`
- Claude Desktop: add `{"mcpServers": {"open-vision": {"command": "vision", "args": ["mcp"]}}}`
  to the config file (Settings > Developer > Edit Config).

If the MCP tools are not available but a shell is, the same actions work through the CLI:
`vision ask "<request>"`, `vision screen "<question>"`, `vision suggest`, `vision doctor`.

Vision's animated eye appears on the user's monitor and lights up while you call its
tools, so the user can see when Vision is working for you.

## How to work

1. **Look before you guess.** When the user mentions something on their screen ("this
   error", "what am I looking at"), call `screenshot` first. Use `monitor: 0` for all monitors.
2. **Build in the workspace.** Create projects with `write_file` (paths are relative to the
   Vision workspace, never absolute). For Python, run `check_python_file` afterwards: it
   reports syntax errors and missing packages.
3. **Ask before installing.** If `check_python_file` reports missing packages, tell the user
   which ones and why, and only call `install_python_packages` / `install_system_tool` after
   they agree. Never install anything they did not ask for.
4. **Run only what they asked for.** Use `run_python` to test a script the user wants run.
   Games and GUI apps open a window on their screen; say so first.
5. **Prefer the specific tool.** Vision has 175+ tools in toolkits such as `dev_tools`
   (git, linting, project scaffolds), `data_tools` (CSV/JSON), `math_tools`, `time_tools`,
   `net_tools`, `sys_tools` (battery, disk, processes), `productivity` (notes, tasks, habits,
   reminders), `knowledge`, `media_tools` and `crypto_tools`. Pick the narrowest one instead of
   writing code for something a tool already does.
6. **Report what changed.** After acting, tell the user the files created, commands run and
   anything installed, with paths.

## Safety

- Destructive tools (shell, killing processes) are hidden unless the user started the
  server with `--allow-dangerous` and enabled `safety.allow_shell`. Do not ask them to turn
  that on just to save a step.
- Deletes go to the workspace `.trash`, and every call is written to Vision's audit log.
- Never put secrets, tokens or passwords into files or notes; Vision redacts them from
  tool output, but do not rely on that.

## Examples

**"Make me a snake game in Python and run it"**
`write_file("snake/snake.py", ...)` → `check_python_file("snake/snake.py")` → reports
`pygame` missing → ask "Can I install pygame?" → `install_python_packages(["pygame"], reason="snake game")` →
`run_python("snake/snake.py")`.

**"Why is my build failing?"** → `screenshot` → read the error → fix the file with
`write_file(..., overwrite=true)` → explain the fix.

**"Add 'call the dentist' to my tasks for Friday"** → `task_add` with the due date.
