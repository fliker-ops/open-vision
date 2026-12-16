"""Claude through the Claude Code CLI, so a Claude Pro or Max plan can power Vision.

``claude -p`` runs with the account the user signed in with (``claude`` → login), so no API
key is needed. Claude Code's own tools and MCP servers are switched off for these calls:
Vision keeps control of every tool, and its permission prompts still apply. Tool calls are
asked for as a small JSON object that this adapter parses back into ``ToolCall`` objects.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import uuid
from typing import Any

from openvision.llm.base import LLMError, LLMProvider, LLMResponse, Message, ToolCall, ToolSpec

PROTOCOL = """\
# How to answer
You are running inside Open Vision. You cannot run tools yourself; Vision runs them for you.
Answer with ONE JSON object and nothing else, in one of these two shapes:
{"tool_calls": [{"name": "<tool name>", "arguments": {...}}], "say": "<optional short note>"}
{"reply": "<your answer to the user, Markdown allowed>"}
Use only tools from the list below, with arguments that match their schema. After tool calls
you will receive their results and can call more tools or reply.

# Tools
"""


def _render_tools(tools: list[ToolSpec]) -> str:
    return "\n".join(
        f"- {t.name}: {t.description.strip()}\n  arguments schema: "
        f"{json.dumps(t.parameters, ensure_ascii=False, separators=(',', ':'))}"
        for t in tools
    )


def _render_history(messages: list[Message]) -> tuple[str, list[bytes]]:
    """Flatten the conversation into one prompt; returns the text and any images."""
    parts: list[str] = []
    images: list[bytes] = []
    for m in messages:
        if m.role == "user":
            parts.append(f"[user]\n{m.content}")
            images.extend(m.images)
        elif m.role == "assistant":
            calls = [{"name": c.name, "arguments": c.arguments} for c in m.tool_calls]
            body = m.content
            if calls:
                body = json.dumps({"tool_calls": calls, "say": m.content}, ensure_ascii=False)
            parts.append(f"[assistant]\n{body}")
        else:
            tag = "tool error" if m.is_error else "tool result"
            parts.append(f"[{tag} {m.tool_call_id or ''}]\n{m.content}")
            images.extend(m.images)
    parts.append("[now answer with one JSON object, as described]")
    return "\n\n".join(parts), images


def _extract_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    candidates = [fence.group(1)] if fence else []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start:end + 1])
    for c in candidates:
        try:
            data = json.loads(c)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    return None


def parse_reply(text: str, tool_names: set[str]) -> LLMResponse:
    data = _extract_json(text)
    if data is None:
        return LLMResponse(text=text.strip())
    calls = []
    for raw in data.get("tool_calls") or []:
        if isinstance(raw, dict) and raw.get("name") in tool_names:
            args = raw.get("arguments") or {}
            calls.append(ToolCall(id=f"cc_{uuid.uuid4().hex[:10]}", name=raw["name"],
                                  arguments=args if isinstance(args, dict) else {}))
    if calls:
        return LLMResponse(text=str(data.get("say") or ""), tool_calls=calls,
                           stop_reason="tool_use")
    reply = data.get("reply", data.get("say"))
    return LLMResponse(text=str(reply) if reply is not None else text.strip())


class ClaudeCodeProvider(LLMProvider):
    is_local = False

    def __init__(self, model: str = "sonnet", vision: bool = True, timeout: float = 180.0,
                 command: str | None = None) -> None:
        exe = command or shutil.which("claude")
        if not exe:
            raise LLMError("Claude Code is not installed. Install it with: "
                           "curl -fsSL https://claude.ai/install.sh | bash  — then run `claude` "
                           "once to sign in with your Claude plan.")
        self.exe = exe
        self.model = model
        self.supports_vision = vision
        self.timeout = timeout
        self.name = f"claude-code:{model}"

    def _command(self, system: str) -> list[str]:
        return [self.exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json",
                "--verbose", "--model", self.model, "--tools", "", "--strict-mcp-config",
                "--no-session-persistence", "--system-prompt", system]

    def chat(self, messages: list[Message], *, system: str = "",
             tools: list[ToolSpec] | None = None) -> LLMResponse:
        tools = tools or []
        full_system = system
        if tools:
            full_system = f"{system}\n\n{PROTOCOL}{_render_tools(tools)}"
        else:
            full_system = f"{system}\n\nAnswer the user directly in plain text."
        prompt, images = _render_history(messages)
        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        if self.supports_vision:
            for img in images[-4:]:
                content.append({"type": "image", "source": {
                    "type": "base64", "media_type": "image/png",
                    "data": base64.b64encode(img).decode()}})
        line = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # use the plan
        try:
            proc = subprocess.run(self._command(full_system), input=line + "\n", text=True,
                                  capture_output=True, timeout=self.timeout, env=env)
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"Claude Code did not answer within {self.timeout:.0f}s") from exc
        except OSError as exc:
            raise LLMError(f"Could not start Claude Code: {exc}") from exc
        result = None
        for out_line in proc.stdout.splitlines():
            try:
                event = json.loads(out_line)
            except ValueError:
                continue
            if event.get("type") == "result":
                result = event
        if result is None:
            detail = (proc.stderr or proc.stdout or "no output").strip()[-400:]
            raise LLMError(f"Claude Code failed: {detail}")
        if result.get("is_error"):
            raise LLMError(f"Claude Code: {str(result.get('result') or result)[:400]}")
        text = str(result.get("result") or "")
        if not tools:
            return LLMResponse(text=text.strip(), model=self.name)
        resp = parse_reply(text, {t.name for t in tools})
        resp.model = self.name
        return resp

    def available(self) -> bool:  # pragma: no cover - depends on the machine
        return bool(shutil.which("claude"))
