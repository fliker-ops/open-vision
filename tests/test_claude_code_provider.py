"""The Claude Code adapter, driven against a fake `claude` executable."""

from __future__ import annotations

import json
import stat
import sys
import tomllib
from pathlib import Path

import pytest

from openvision.cli import enable_claude_plan
from openvision.config import AppConfig
from openvision.llm.base import Message, ToolSpec
from openvision.llm.claude_code_provider import ClaudeCodeProvider, parse_reply

TOOLS = [ToolSpec("write_file", "Write a file", {"type": "object", "properties": {
    "path": {"type": "string"}, "content": {"type": "string"}}})]

FAKE = """#!{py}
import json, os, sys
args = sys.argv[1:]
event = json.loads(sys.stdin.readline())
log = {{"args": args, "event": event, "has_key": "ANTHROPIC_API_KEY" in os.environ}}
open(os.environ["FAKE_LOG"], "w").write(json.dumps(log))
print(json.dumps({{"type": "system", "subtype": "init"}}))
print(json.dumps({{"type": "result", "is_error": False, "result": os.environ["FAKE_REPLY"]}}))
"""


@pytest.fixture()
def fake_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    if sys.platform == "win32":
        pytest.skip("shebang script")
    exe = tmp_path / "claude"
    exe.write_text(FAKE.format(py=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.json"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-not-be-passed")
    return exe


def test_tool_call_round_trip(fake_claude: Path, monkeypatch: pytest.MonkeyPatch,
                              tmp_path: Path) -> None:
    reply = {"tool_calls": [{"name": "write_file",
                             "arguments": {"path": "snake.py", "content": "x"}}]}
    monkeypatch.setenv("FAKE_REPLY", "```json\n" + json.dumps(reply) + "\n```")
    p = ClaudeCodeProvider("sonnet", command=str(fake_claude))
    resp = p.chat([Message("user", "créame un snake", images=[b"\x89PNG"])],
                  system="Eres Vision.", tools=TOOLS)
    assert [c.name for c in resp.tool_calls] == ["write_file"]
    assert resp.tool_calls[0].arguments["path"] == "snake.py"
    log = json.loads((tmp_path / "log.json").read_text())
    args = log["args"]
    assert args[args.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in args
    assert "write_file" in args[args.index("--system-prompt") + 1]
    assert not log["has_key"]  # the plan is used, not an API key
    kinds = [c["type"] for c in log["event"]["message"]["content"]]
    assert kinds == ["text", "image"]


def test_plain_reply(fake_claude: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_REPLY", '{"reply": "¡Hola!"}')
    p = ClaudeCodeProvider(command=str(fake_claude))
    assert p.chat([Message("user", "hola")], tools=TOOLS).text == "¡Hola!"


def test_parse_reply_ignores_unknown_tools_and_bad_json() -> None:
    assert parse_reply('{"tool_calls":[{"name":"rm_rf","arguments":{}}],"say":"x"}',
                       {"write_file"}).tool_calls == []
    assert parse_reply("solo texto", {"write_file"}).text == "solo texto"


def test_enable_claude_plan_updates_example_config() -> None:
    example = Path("src/openvision/config.example.toml").read_text(encoding="utf-8")
    text = enable_claude_plan(example, "opus")
    cfg = AppConfig.model_validate(tomllib.loads(text))
    assert cfg.llm.providers[0].kind == "claude-code"
    assert cfg.llm.providers[0].model == "opus"
    assert cfg.llm.vision_providers[0].kind == "claude-code"
    assert cfg.llm.privacy_mode == "cloud_first"
    assert enable_claude_plan(text) == text
