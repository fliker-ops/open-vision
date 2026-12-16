# Changelog

## 0.1.0 — 2026-12-16

First public release.

* Owner-only voice control: speaker verification with calibrated per-person thresholds,
  multi-user profiles and adaptive enrollment (ECAPA-TDNN or built-in MFCC encoder).
* Offline wake word and speech-to-text (faster-whisper), text-to-speech.
* Screen understanding with any vision model.
* Agent loop with 178 tools in 20 toolkits and dynamic tool loading.
* Build-and-run workflow with dependency detection and consent for installs and execution.
* Claude (Opus 5.5), Ollama and OpenAI-compatible providers with fallback and privacy modes.
* Proactive suggestions that learn from feedback.
* Animated eye on a monitor chosen at first run (`vision face setup` to change it).
* Risk-tiered permissions, audit log, secret redaction, workspace sandbox.
* Local HTTP API, plugin entry points.
* Claude integration: `vision mcp` MCP server (all tools plus `screenshot`),
  `vision connect-claude`, the eye reacting to Claude's tool calls, and a Claude skill in `integrations/claude-skill/open-vision`.
* `open-vision` command alias, so `uvx open-vision` works once the package is on PyPI.
* Release workflow that publishes to PyPI with Trusted Publishing when a GitHub release is created.
* `server.json` for the official MCP Registry.
* README: one-line `uvx` try-out and Claude Code setup, absolute links so the PyPI page renders,
  roadmap and community sections, social preview image.
