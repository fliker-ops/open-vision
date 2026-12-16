# Install Open Vision

Five steps, about ten minutes. Open Vision runs on Windows, macOS and Linux.

## 1. Install Python 3.11 or newer and Git

| System | How |
|---|---|
| **Windows** | Install Python from [python.org](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"** in the installer. Install [Git for Windows](https://git-scm.com/download/win). Or in a terminal: `winget install Python.Python.3.12 Git.Git` |
| **macOS** | `brew install python@3.12 git` (needs [Homebrew](https://brew.sh)) |
| **Linux (Debian/Ubuntu)** | `sudo apt install python3 python3-venv python3-pip git libportaudio2` |

Check it worked: `python --version` (or `python3 --version`) should print 3.11, 3.12 or 3.13. Newer Pythons (3.14+) may lack ready-made voice packages: on Fedora, use `sudo dnf install python3.13` and `python3.13 -m venv .venv`.

## 2. Install Open Vision

```bash
python -m venv vision-env
# Windows:      vision-env\Scripts\activate
# macOS/Linux:  source vision-env/bin/activate
pip install "open-vision-ai[all]"
```

`[all]` brings voice, screen, the eye, Claude and the MCP server. If you only want to type
(no microphone), `open-vision-ai[claude,screen]` is lighter.

> Already use [uv](https://docs.astral.sh/uv/)? `uv tool install "open-vision-ai[all]"` does steps 1–2 in one line.

## 3. Choose a brain

Pick **one**:

* **Claude** (best answers): get an API key at [console.anthropic.com](https://console.anthropic.com) and set it:
  * Windows (PowerShell): `setx ANTHROPIC_API_KEY "sk-ant-..."` then open a new terminal
  * macOS/Linux: `export ANTHROPIC_API_KEY="sk-ant-..."` (add it to `~/.bashrc` or `~/.zshrc`)
  * Have a Claude Pro or Max plan instead? Install [Claude Code](https://claude.ai/install.sh), run `claude` once to sign in, then `vision use-claude-plan`. No API key needed.
* **100 % local and free**: install [Ollama](https://ollama.com), then
  `ollama pull qwen3:8b` and `ollama pull qwen2.5vl:7b`. Needs about 8 GB of free RAM.

## 4. First run

```bash
vision init                  # creates ~/.openvision/config.toml, asks which monitor shows the eye, checks everything
vision voice enroll --owner  # read 6 phrases so Vision learns your voice
```

`vision init` ends with a health check (`vision doctor`). Anything red tells you what is missing.

## 5. Talk to it

```bash
vision listen    # hands-free: "Vision, make me a snake game in Python"
vision app       # type instead of talking, in a terminal-style window
vision chat      # the same, inside your terminal
```

## Use it from Claude Code or Claude Desktop

```bash
claude mcp add open-vision -- vision mcp   # Claude Code
vision connect-claude                      # prints the Claude Desktop config
```

## Problems?

| What you see | Fix |
|---|---|
| `vision: command not found` | Activate the environment again (step 2), or open a new terminal |
| `git` not found during install | Install Git (step 1) |
| No microphone / `PortAudio library not found` | Linux: `sudo apt install libportaudio2`. Check the mic in your system settings |
| The eye window does not open on Linux | `sudo apt install python3-gi gir1.2-webkit2-4.1` |
| Claude says the key is missing | Open a new terminal after `setx` |

Still stuck? [Open an issue](https://github.com/fliker-ops/open-vision/issues/new/choose) with the output of `vision doctor`.
