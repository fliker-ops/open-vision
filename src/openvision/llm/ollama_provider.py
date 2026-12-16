"""Local models through Ollama's ``/api/chat`` endpoint (tools + images supported)."""

from __future__ import annotations

import base64
import uuid
from typing import Any

import httpx

from openvision.llm.base import LLMError, LLMProvider, LLMResponse, Message, ToolCall, ToolSpec


class OllamaProvider(LLMProvider):
    is_local = True

    def __init__(self, model: str, base_url: str = "http://127.0.0.1:11434",
                 vision: bool = False, timeout: float = 120.0) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.supports_vision = vision
        self.timeout = timeout
        self.name = f"ollama:{model}"

    @staticmethod
    def _to_api(messages: list[Message], system: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        if system:
            out.append({"role": "system", "content": system})
        for m in messages:
            item: dict[str, Any] = {"role": m.role, "content": m.content}
            if m.images:
                item["images"] = [base64.b64encode(i).decode() for i in m.images]
            if m.tool_calls:
                item["tool_calls"] = [
                    {"function": {"name": c.name, "arguments": c.arguments}} for c in m.tool_calls
                ]
            out.append(item)
        return out

    def chat(self, messages: list[Message], *, system: str = "",
             tools: list[ToolSpec] | None = None) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model, "stream": False, "messages": self._to_api(messages, system),
        }
        if tools:
            payload["tools"] = [
                {"type": "function", "function": {
                    "name": t.name, "description": t.description, "parameters": t.parameters}}
                for t in tools
            ]
        try:
            r = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama error: {exc}") from exc
        msg = r.json().get("message", {})
        calls = [
            ToolCall(id=uuid.uuid4().hex[:12], name=c["function"]["name"],
                     arguments=c["function"].get("arguments") or {})
            for c in msg.get("tool_calls") or []
        ]
        return LLMResponse(text=msg.get("content", ""), tool_calls=calls,
                           stop_reason="tool_use" if calls else "end_turn", model=self.model)

    def available(self) -> bool:  # pragma: no cover - network dependent
        try:
            return httpx.get(f"{self.base_url}/api/tags", timeout=2).status_code == 200
        except httpx.HTTPError:
            return False
