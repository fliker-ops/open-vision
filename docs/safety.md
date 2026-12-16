# Safety model

Vision acts on your computer, so every action has a risk level.

| Level | Examples | What happens |
|---|---|---|
| 🟢 `SAFE` | read files, write *new* files in the workspace, math, search | runs directly |
| 🟡 `CONFIRM` | install packages or programs, run generated code, overwrite or delete files, open apps, commits, downloads | Vision shows exactly what will run and waits for **y** |
| 🔴 `DANGEROUS` | arbitrary shell commands, killing processes | you must type **si** every time; never covered by a session grant |

## Guarantees

* **Workspace sandbox.** File tools resolve every path inside `workspace` and refuse anything
  that escapes it (`../`, absolute paths, zip entries).
* **Recoverable deletes.** `delete_file` moves items to `.trash` in the workspace.
* **Shell off by default.** `run_shell` is hidden from the model unless
  `safety.allow_shell = true`, and a denylist blocks destructive commands before you are asked.
* **Installs are explicit.** Vision shows the exact `pip`/`winget`/`brew`/`apt` command.
* **Secret redaction.** API keys, tokens, private keys, passwords and card numbers are masked
  in what you send to a model, in tool results and in the audit log.
* **Audit trail.** Every permission decision and tool call is appended to
  `~/.openvision/audit.jsonl` (`/audit` in chat shows the latest).
* **Local API.** `vision serve` binds to `127.0.0.1`, needs a random bearer token, and denies
  actions that need approval unless a terminal is attached.
* **Voice lock.** Only the enrolled owner's voice is obeyed (see [voice-id.md](voice-id.md)),
  and approvals are still required.

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
