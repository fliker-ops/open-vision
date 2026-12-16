# Using Open Vision from Claude

Open Vision can run *inside* Claude. Claude keeps the conversation; Vision supplies the hands
and eyes on your computer.

| Piece | What it does |
|---|---|
| `vision mcp` | An MCP server over stdio. It publishes Vision's tools and a `screenshot` tool. |
| Claude skill (`integrations/claude-skill/open-vision/SKILL.md`) | Tells Claude when to use Vision and the safe way to do it. |

## 1. Install

```bash
pip install "open-vision-ai[all] @ git+https://github.com/fliker-ops/open-vision"
vision init
```

## 2. Connect the MCP server

**Claude Code**

```bash
claude mcp add open-vision -- vision mcp
```

**Claude Desktop**: Settings > Developer > Edit Config, then add the block that
`vision connect-claude` prints (it uses the full path of `vision` on your machine):

```json
{
  "mcpServers": {
    "open-vision": { "command": "/full/path/to/vision", "args": ["mcp"] }
  }
}
```

Restart Claude. You should see the `open-vision` tools in the tools menu.

Options:

| Flag | Effect |
|---|---|
| `--toolkits dev_tools,file_ops` | Expose only these toolkits (fewer tools, faster for Claude to choose) |
| `--no-face` | Don't show Vision's eye. By default the eye you set up with `vision init` appears and glows while Claude uses a tool (cyan for screenshots, green while working, red on errors). |
| `--allow-dangerous` | Also expose shell and process-killing tools. Needs `safety.allow_shell = true` too. |
| `-c path/to/config.toml` | Use another config file |

## 3. Add the skill

* **Claude Code:** copy `integrations/claude-skill/open-vision` to `~/.claude/skills/open-vision`
  (or `.claude/skills/` inside a project).
* **Claude app:** zip the `open-vision` folder and upload it under Settings > Capabilities > Skills.

## Safety model

* Claude asks you before each tool call (that is the MCP client's job), so Vision does not
  prompt a second time for normal actions.
* Tools rated `DANGEROUS` are not even listed unless you opt in with both switches above.
* File tools are confined to your Vision workspace; deletes go to `.trash`.
* Tool output is redacted for secrets and capped at 50,000 characters.
* Every call is appended to `~/.openvision/audit.jsonl`.

## Try it

> "Make me a snake game in Python, install what it needs and run it."

Claude writes `snake/snake.py` with `write_file`, runs `check_python_file`, asks you before
`install_python_packages(["pygame"])`, then starts it with `run_python`.

> "What's this error on my screen?"

Claude calls `screenshot`, reads the error and fixes the file.
