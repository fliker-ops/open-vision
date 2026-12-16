# Architecture

Open Vision is a single Python package (`openvision`) with small, replaceable layers. Every
layer talks to the next through a plain interface, so each one can be tested alone and swapped
without touching the rest.

```mermaid
flowchart TB
    CLI[cli.py · typer] --> A[assistant.py · Assistant]
    SRV[server/app.py · FastAPI] --> A
    VOICE[voice/pipeline.py] --> A
    A --> FAST[fastpath.py]
    A --> AG[agent/loop.py · Agent]
    AG --> LLM[llm/router.py · LLMRouter]
    LLM --> C[anthropic_provider]
    LLM --> O[ollama_provider]
    LLM --> OA[openai_provider]
    AG --> SEL[tools/selection.py]
    SEL --> REG[tools/base.py · ToolRegistry]
    REG --> KITS[20 toolkits · 178 tools]
    KITS --> CTX[context.py · ToolContext]
    CTX --> PERM[safety/permissions.py]
    CTX --> DEPS[deps.py · DependencyManager]
    CTX --> MEM[memory/store.py]
    CTX --> SCHED[scheduler.py]
    PERM --> AUD[safety/audit.py]
    A --> FACE[face/ · server + window]
    PRO[proactive/engine.py] --> MEM
```

## Layers

| Module | Responsibility |
|---|---|
| `config.py` | One TOML file + `OPENVISION_*` environment overrides, validated with pydantic. |
| `llm/` | Provider-neutral `Message`/`ToolSpec`/`LLMResponse` types and three adapters. The router applies the privacy mode, sends images only to vision-capable models and falls back on errors. Claude uses the official SDK with adaptive thinking, effort control and server-side refusal fallback. |
| `agent/loop.py` | The tool loop: model → tool calls → permission-gated execution → results back to the model, with a step limit, error capture and secret redaction. |
| `tools/` | A decorator turns a typed Python function into a tool; the JSON schema comes from type hints and the docstring. Toolkits are plain modules with `register(registry)`. |
| `tools/selection.py` | **Dynamic tool loading**: core toolkits are always sent, others are matched by Spanish/English keywords, and `find_tools` lets the model enable anything else mid-task. |
| `safety/` | Risk tiers (`SAFE`, `CONFIRM`, `DANGEROUS`), session grants, audit log, redaction. |
| `deps.py` | Finds the imports a program needs (AST), maps them to PyPI names and installs with consent; installs system programs through winget/Homebrew/apt. |
| `voice/` | Pure-NumPy features, two speaker encoders, calibrated profiles, verifier, VAD, Whisper STT, TTS, wake word, and the pipeline that ties them together. |
| `vision/` | Screen capture, scaled for vision models. |
| `memory/` | SQLite: conversation turns, facts, usage events, suggestion feedback. |
| `proactive/` | Rule-based and model-assisted suggestions, quiet hours, cooldowns and muting. |
| `face/` | A procedural canvas animation, a localhost state server, monitor detection, the first-run wizard and a frameless window. |

## The agent loop

1. The user message (secrets redacted) is appended to the history.
2. `select_tools` picks the tool set for this request.
3. The model answers with text or tool calls.
4. Each call runs through the registry. Tools that change anything call
   `ctx.permissions.request(...)`; a refusal becomes an error the model can see and work around.
5. Results (truncated and redacted) go back to the model, paired with their call ids.
6. Repeat until the model answers without tools or `max_tool_steps` is reached.

## Events

Components communicate through `ctx.emit(event, **data)`. The terminal UI and the face both
subscribe:

| Event | Emitted when | Face expression |
|---|---|---|
| `thinking` | a request reaches the model | thinking (violet) |
| `tool_start` / `tool_end` | a tool runs | working (green) |
| `permission` | Vision needs your approval | alert (red) |
| `reply` | an answer is ready | speaking |
| `reminder` | a reminder or timer fires | alert |
| `file_written` | a file is created | — |
