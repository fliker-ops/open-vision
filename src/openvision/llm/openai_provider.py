"""Any OpenAI-compatible Chat Completions server (OpenRouter, LM Studio, vLLM, llama.cpp...)."""

from __future__ import annotations

import base64
import json
import os
from typing import Any

import httpx

from openvision.llm.base import LLMError, LLMProvider, LLMResponse, Message, ToolCall, ToolSpec


class OpenAICompatProvider(LLMProvider):
    def __init__(self, model: str, base_url: str = "https://openrouter.ai/api/v1",
                 api_key_env: str | None = "OPENROUTER_API_KEY", vision: bool = False,
                 timeout: float = 120.0) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = os.environ.get(api_key_env, "") if api_key_env else ""
        self.supports_vision = vision
        self.timeout = timeout
        self.is_local = "127.0.0.1" in base_url or "localhost" in base_url
        self.name = f"openai:{model}"

    @staticmethod
    def _to_api(messages: list[Message], system: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "system", "content": system}] if system else []
        for m in messages:
            if m.role == "tool":
                out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
            elif m.role == "assistant":
                item: dict[str, Any] = {"role": "assistant", "content": m.content or None}
                if m.tool_calls:
                    item["tool_calls"] = [
                        {"id": c.id, "type": "function",
                         "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                        for c in m.tool_calls
                    ]
                out.append(item)
            elif m.images:
                parts: list[dict[str, Any]] = [
                    {"type": "image_url", "image_url": {
                        "url": "data:image/png;base64," + base64.b64encode(i).decode()}}
                    for i in m.images
                ]
                parts.append({"type": "text", "text": m.content})
                out.append({"role": "user", "content": parts})
            else:
                out.append({"role": "user", "content": m.content})
        return out

    def chat(self, messages: list[Message], *, system: str = "",
             tools: list[ToolSpec] | None = None) -> LLMResponse:
        payload: dict[str, Any] = {"model": self.model, "messages": self._to_api(messages, system)}
        if tools:
            payload["tools"] = [
                {"type": "function", "function": {
                    "name": t.name, "description": t.description, "parameters": t.parameters}}
                for t in tools
            ]
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            r = httpx.post(f"{self.base_url}/chat/completions", json=payload, headers=headers,
                           timeout=self.timeout)
            r.raise_for_status()
            choice = r.json()["choices"][0]
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            raise LLMError(f"OpenAI-compatible backend error: {exc}") from exc
        msg = choice.get("message", {})
        calls = []
        for c in msg.get("tool_calls") or []:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(id=c["id"], name=c["function"]["name"], arguments=args))
        return LLMResponse(text=msg.get("content") or "", tool_calls=calls,
                           stop_reason=choice.get("finish_reason", ""), model=self.model)
