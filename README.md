<div align="center">

<img src="https://raw.githubusercontent.com/fliker-ops/open-vision/main/docs/assets/vision-eye.png" alt="Open Vision" width="560">

# Open Vision

**A private, voice-locked, screen-aware personal AI assistant that builds software for you,
asks before it touches your system, and tells you things before you ask.**

[![CI](https://github.com/fliker-ops/open-vision/actions/workflows/ci.yml/badge.svg)](https://github.com/fliker-ops/open-vision/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Tools](https://img.shields.io/badge/tools-178-gold)
![License](https://img.shields.io/badge/license-Apache--2.0-green)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)

**[Website, install guide and full tool catalog →](https://fliker-ops.github.io/open-vision/)**
[![GitHub stars](https://img.shields.io/github/stars/fliker-ops/open-vision?style=social)](https://github.com/fliker-ops/open-vision/stargazers)

**[Install](https://github.com/fliker-ops/open-vision/blob/main/docs/install.md)** · [Español](https://github.com/fliker-ops/open-vision/blob/main/README.es.md) · [Tools](https://github.com/fliker-ops/open-vision/blob/main/docs/tools.md) ·
[Architecture](https://github.com/fliker-ops/open-vision/blob/main/docs/architecture.md) · [Voice ID](https://github.com/fliker-ops/open-vision/blob/main/docs/voice-id.md) · [Safety](https://github.com/fliker-ops/open-vision/blob/main/docs/safety.md)

</div>

<!-- mcp-name: io.github.fliker-ops/open-vision -->

## See it in action

<div align="center">
<a href="https://github.com/fliker-ops/open-vision/blob/main/docs/assets/demo.mp4"><img src="https://raw.githubusercontent.com/fliker-ops/open-vision/main/docs/assets/demo.gif" alt="Open Vision demo: the eye, a snake game it wrote and ran, reading the screen, and tools" width="720"></a>
<br><sub>▶ <a href="https://github.com/fliker-ops/open-vision/blob/main/docs/assets/demo.mp4"><b>Watch the full 3-minute demo</b></a> (Spanish): voice lock, first-run monitor setup,
building and running a snake game, reading the screen, 178 tools, proactive tips, safety and Claude.<br>
The tools, the snake game and the voice check run for real; the model's replies are scripted and the terminal is a rendered replay.<br>Recorded with the previous design of the eye.</sub>
</div>

---

## Why Open Vision

| | |
|---|---|
| 🎙️ **Answers only your voice** | Learns your voiceprint from six phrases. Strangers are rejected *before* their speech is transcribed or sent anywhere. Household members can be enrolled and are told apart from you. |
| 👁️ **Sees your screen** | "Vision, what's this error?" takes a screenshot and explains it with a vision model. |
| 🛠️ **Builds things** | "Make me a snake game in Python" → writes the project, checks the imports, **asks before installing** missing packages, **asks before running**, fixes errors it hits. |
| 🧰 **178 tools** | Git, files, data, math, dates, network, system, notes, habits, weather, translation, images… loaded on demand so even small local models stay sharp. |
| 💡 **Proactive** | Low battery, low disk, a tool that keeps failing, a project without git: Vision speaks up, and learns which suggestions you ignore. |
| 🔒 **Safe by design** | Risk-tiered permissions, a recoverable trash, workspace sandbox, secret redaction and an append-only audit log. |
| 🧠 **Any model** | Claude (Opus 5.5 by default), local models through Ollama, or any OpenAI-compatible server, with automatic fallback and a `local_only` privacy mode. |
| 🤝 **Works inside Claude** | `vision mcp` turns Vision into an MCP server and ships a Claude skill, so Claude Desktop and Claude Code can see your screen and use all of Vision's tools, with the eye lighting up on your monitor while Claude works. |
| ⌨️ **Type instead of talk** | `vision app` opens a full-screen HUD: a terminal-style transcript, the light core in the middle and live system stats. Ask for a snake game, then just type *ábrelo* / *run it* to play it. |
| ✨ **A face** | *The core*: a sphere of light with orbiting rings on the monitor you choose. It listens, thinks, works and speaks with you, and its color tells you which. |

<div align="center">
<img src="https://raw.githubusercontent.com/fliker-ops/open-vision/main/docs/assets/vision-states.png" alt="Vision's expressions" width="900">
<br><sub>idle · listening · thinking · working · speaking · alert</sub>
</div>

## Install

Needs Python 3.11 to 3.13. **Step-by-step guide for Windows, macOS and Linux, with fixes for common problems: [docs/install.md](https://github.com/fliker-ops/open-vision/blob/main/docs/install.md)**

The short version:

```bash
pip install "open-vision-ai[all]"
vision init                          # config + choose the monitor for the eye + health check
vision voice enroll --owner          # read 6 phrases so Vision learns your voice
vision listen                        # hands-free: "Vision, make me a snake game in Python"
```

Prefer typing? `vision app` opens the HUD window ([see it](#type-instead-of-talk)); `vision chat` does the same inside your terminal. One-off? `vision ask "what's the weather in San Salvador?"`.

**Try it without installing anything** (needs [uv](https://docs.astral.sh/uv/)):

```bash
uvx --from "open-vision-ai[claude]" vision chat
```

**Give Claude Code eyes and Vision's tools in one line:**

```bash
claude mcp add open-vision -- uvx --from "open-vision-ai[mcp]" vision mcp
```

### Connect a brain

Vision needs a model to think with. Pick one; you can set several and Vision falls back
from one to the next.

**1. Your Claude Pro or Max plan (no API key).** Vision talks to Claude through
[Claude Code](https://claude.com/claude-code), using the account you signed in with.

```bash
curl -fsSL https://claude.ai/install.sh | bash   # install Claude Code (Windows: see claude.com/claude-code)
claude                                           # sign in once with your Claude account, then /exit
vision use-claude-plan                           # Vision now thinks with your plan (add --model opus for the strongest)
vision app
```

Usage counts against your plan's limits, and each answer takes a few seconds longer than
with the API because Claude Code starts for every step.

**2. Claude with an API key (pay per use).** Create a key at
[console.anthropic.com](https://console.anthropic.com), then:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."             # Windows: setx ANTHROPIC_API_KEY "sk-ant-..."
vision doctor                                    # checks that Claude answers
```

**3. Free and 100% local with Ollama.** Nothing leaves your computer.

```bash
# install Ollama from https://ollama.com, then:
ollama pull qwen3:8b          # the agent
ollama pull qwen2.5vl:7b      # reads your screen
```

and in `~/.openvision/config.toml` set `privacy_mode = "local_only"`. An 8 GB GPU or 16 GB of
RAM is enough for these models; smaller ones such as `qwen3:4b` work on lighter machines.

**4. Other local or hosted servers.** LM Studio, vLLM, llama.cpp server, OpenRouter, or anything
OpenAI-compatible:

```toml
[[llm.providers]]
kind = "openai"
model = "qwen3-8b"                       # the model name your server shows
base_url = "http://127.0.0.1:1234/v1"    # LM Studio's default
# api_key_env = "OPENROUTER_API_KEY"     # only for hosted services
```

**And the other way around: use Vision from Claude.** With a Claude plan you can also let
Claude Code drive Vision's tools: `claude mcp add --scope user open-vision -- vision mcp`
(see [Use Vision from Claude](#use-vision-from-claude)).

Providers are tried in order and fall back automatically. With
`privacy_mode = "local_only"` nothing ever leaves your machine.

## What it looks like

```text
tú › créame un juego de snake en Python
  ⚙ write_file…
  📄 ~/VisionWorkspace/snake/snake.py
  ⚙ check_python_file…
╭─ 🔐 Install Python packages ─────────────────────── risk: confirm ─╮
│ snake.py needs: pygame                                              │
│ $ python -m pip install pygame                                      │
╰─────────────────────────────────────────────────────────────────────╯
¿Lo permito? [y/n]: y
╭─ 🔐 Run generated code ──────────────────────────── risk: confirm ─╮
│ $ python ~/VisionWorkspace/snake/snake.py                           │
╰─────────────────────────────────────────────────────────────────────╯
¿Lo permito? [y/n]: y
╭─ 👁 Vision ─────────────────────────────────────────────────────────╮
│ ¡Listo! Tu juego está en snake/snake.py. Usa las flechas para       │
│ moverte; la serpiente acelera cada 5 manzanas.                      │
╰─────────────────────────────────────────────────────────────────────╯
```

## Type instead of talk

Not everyone wants to talk to their computer. `vision app` opens a HUD with the light core in
the middle, a terminal-style transcript on the left and live system stats (CPU, RAM, disk,
battery, model, uptime) on the right. Type a request, watch the tools Vision uses, and approve installs or runs with a click
(or the `s` / `n` keys). Say *créame un juego de snake en Python*, then *ábrelo*, and the game
starts: Vision remembers the last program it built, even after a restart.

<div align="center">
<img src="https://raw.githubusercontent.com/fliker-ops/open-vision/main/docs/assets/app.png" alt="Open Vision's HUD window: building a snake game and asking permission to run it" width="760">
</div>

## Architecture

```mermaid
flowchart LR
    subgraph Input
      MIC[🎙️ Microphone] --> VAD[Voice activity<br/>detection]
      VAD --> SV{Speaker<br/>verification}
      SV -- owner --> STT[Whisper STT<br/>offline]
      SV -- stranger --> DROP[🔇 ignored]
      STT --> WAKE[Wake word]
      KB[⌨️ vision chat] --> CORE
      API[🌐 Local API] --> CORE
    end
    WAKE --> CORE[Assistant]
    CORE --> FAST[Fast path<br/>no model needed]
    CORE --> AGENT[Agent loop]
    AGENT <--> ROUTER[LLM router<br/>Claude · Ollama · OpenAI-compatible]
    AGENT --> SEL[Dynamic tool<br/>selection]
    SEL --> TOOLS[178 tools]
    TOOLS --> GATE{Permission<br/>gate}
    GATE --> AUDIT[(Audit log)]
    CORE --> MEM[(Local memory<br/>SQLite)]
    PRO[Proactive engine] --> CORE
    MEM --> PRO
    CORE --> FACE[👁️ Face]
    CORE --> TTS[🔊 Voice]
```

How a request flows through the agent:

```mermaid
sequenceDiagram
    participant U as You
    participant V as Vision
    participant M as Model
    participant T as Tools
    U->>V: "Make me a snake game"
    V->>M: request + core tools + matching toolkits
    M->>T: write_file(snake/snake.py)
    M->>T: check_python_file → pygame missing
    T-->>U: 🔐 install pygame?
    U-->>T: yes
    M->>T: run_python(snake.py)
    T-->>U: 🔐 run it?
    U-->>T: yes
    M-->>V: "Done! Use the arrow keys…"
    V-->>U: 🔊 + 👁️ speaking
```

More in [docs/architecture.md](https://github.com/fliker-ops/open-vision/blob/main/docs/architecture.md).

## Commands

| Command | What it does |
|---|---|
| `vision init` | Create the config, choose the eye's monitor, run a health check |
| `vision app` | HUD window: core, terminal-style transcript and system stats; permission prompts are buttons |
| `vision chat` | Text chat with the eye on screen (`/screen`, `/suggest`, `/memory`, `/audit`) |
| `vision listen` | Hands-free voice mode with wake word and speaker lock |
| `vision ask "…"` | One request from the shell or a script |
| `vision screen "…"` | Ask about what's on your screen |
| `vision suggest` | Proactive recommendations now |
| `vision voice enroll/test/list/remove` | Manage voiceprints |
| `vision face show/setup/set/monitors` | Show the eye, move it to another monitor, resize it |
| `vision mcp` | Run as an MCP server for Claude Desktop / Claude Code |
| `vision connect-claude` | Print the exact setup for Claude on this machine |
| `vision serve` | Local HTTP API on 127.0.0.1 with a bearer token |
| `vision doctor` | Check models, audio, screen capture and extras |

## How it compares

Open Vision was inspired by two great projects: Stanford's
[OpenJarvis](https://scalingintelligence.stanford.edu/blogs/openjarvis) (a local-first
framework for personal agents) and
[OpenUltron](https://github.com/codeWithNitish01/OpenUltron) (a Windows voice assistant
with voice ID). It is an independent, original implementation that aims to combine their best
ideas in one cross-platform assistant.

| Capability | Open Vision |
|---|---|
| Owner-only voice (speaker verification) | ✅ calibrated per person, multi-user, adaptive, rejects before transcription |
| Offline wake word + speech-to-text | ✅ fuzzy wake word, faster-whisper |
| Screen understanding | ✅ any vision model (Claude, Qwen-VL via Ollama…) |
| Build & run code with consent | ✅ dependency detection → install prompt → run prompt → self-repair |
| Install missing system programs | ✅ winget / Homebrew / apt, always asked |
| Local-first with cloud fallback | ✅ `local_first`, `local_only`, `cloud_first` |
| Tools | ✅ 178, dynamically loaded, plugin entry points |
| Proactive suggestions that learn | ✅ rules + optional model ideas, muted when you dismiss them |
| Animated face on the monitor you pick | ✅ |
| Use it from Claude (MCP server + skill) | ✅ `vision mcp`, `integrations/claude-skill` |
| Safety | ✅ risk tiers, audit log, redaction, workspace sandbox, recoverable trash |
| Platforms | ✅ Windows, macOS, Linux |

## Use Vision from Claude

Vision plugs into Claude two ways, and they work together:

1. **MCP server.** `vision mcp` exposes Vision's tools (plus a `screenshot` tool) to Claude
   Desktop, Claude Code or any MCP client.
   ```bash
   claude mcp add open-vision -- vision mcp      # Claude Code
   vision connect-claude                         # prints the Claude Desktop config for you
   ```
2. **Claude skill.** [`integrations/claude-skill/open-vision`](https://github.com/fliker-ops/open-vision/blob/main/integrations/claude-skill/open-vision/SKILL.md)
   teaches Claude when to reach for Vision and how to use it safely (look at the screen
   first, build in the workspace, ask before installing). Copy the folder to
   `~/.claude/skills/` for Claude Code, or zip it and upload it under Skills in the Claude app.

Shell and process-killing tools stay hidden unless you pass `--allow-dangerous` *and* set
`safety.allow_shell`. Every call lands in Vision's audit log. Details in [docs/claude.md](https://github.com/fliker-ops/open-vision/blob/main/docs/claude.md).

## Extend it

Any Python package can add tools:

```python
# my_vision_plugin.py
from openvision.safety.permissions import Risk

def register(registry):
    @registry.tool(risk=Risk.SAFE)
    def coin_flip(ctx) -> str:
        """Flip a coin."""
        import random
        return random.choice(["heads", "tails"])
```

```toml
[project.entry-points."openvision.plugins"]
coin = "my_vision_plugin:register"
```

See [docs/plugins.md](https://github.com/fliker-ops/open-vision/blob/main/docs/plugins.md) and [examples/](https://github.com/fliker-ops/open-vision/tree/main/examples).

## Privacy

* Voiceprints are stored as numbers in `~/.openvision/voiceprints`; **raw audio is never saved**.
* Speech from anyone who isn't you is discarded before transcription.
* Memory, notes, tasks and the audit log are a local SQLite file and JSON Lines.
* Secrets (API keys, tokens, passwords, card numbers) are redacted before reaching a model.

## Development

```bash
git clone https://github.com/fliker-ops/open-vision && cd open-vision
pip install -e ".[dev]"
pytest            # 60+ tests, no network or microphone needed
ruff check .
```

Contributions are welcome: read [CONTRIBUTING.md](https://github.com/fliker-ops/open-vision/blob/main/CONTRIBUTING.md).

## Roadmap

Ideas, not promises. Each one is a good place to help:

- [x] `pip install open-vision-ai` from PyPI
- [ ] A listing in the official MCP Registry
- [ ] One-click installers for Windows and macOS
- [ ] Wake word and voice packs for more languages (Spanish and English today)
- [ ] A local web page to browse the audit log, memory and suggestions
- [ ] Smart-home toolkit (Home Assistant)
- [ ] Benchmarks: which local models handle Vision's tools best

## Community

* ⭐ **Star the repo** if Vision is useful to you: it is how other people find it.
* 🐛 Found a bug or have an idea? [Open an issue](https://github.com/fliker-ops/open-vision/issues/new/choose).
* 🧩 New here? Look for [`good first issue`](https://github.com/fliker-ops/open-vision/labels/good%20first%20issue)
  or add a tool: it is one typed Python function ([how](https://github.com/fliker-ops/open-vision/blob/main/CONTRIBUTING.md#adding-a-tool)).
* 🎬 Made something with Vision? Share it and tag the repo; we love seeing it.

## License

[Apache 2.0](https://github.com/fliker-ops/open-vision/blob/main/LICENSE) © fliker-ops
