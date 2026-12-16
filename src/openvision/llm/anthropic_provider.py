"""Claude adapter built on the official ``anthropic`` SDK."""

from __future__ import annotations

import base64
import os
from typing import Any

from openvision.llm.base import LLMError, LLMProvider, LLMResponse, Message, ToolCall, ToolSpec


class AnthropicProvider(LLMProvider):
    is_local = False

    def __init__(
        self,
        model: str = "claude-opus-5-5",
        api_key_env: str | None = "ANTHROPIC_API_KEY",
        effort: str | None = "medium",
        vision: bool = True,
        timeout: float = 120.0,
        use_fallbacks: bool = True,
    ) -> None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise LLMError(
                "Install the Claude extra: pip install 'open-vision-ai[claude]'") from exc
        self._anthropic = anthropic
        api_key = os.environ.get(api_key_env) if api_key_env else None
        # With no key the SDK falls back to `ant auth login` credentials.
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout) if api_key \
            else anthropic.Anthropic(timeout=timeout)
        self.model = model
        self.effort = effort
        self.supports_vision = vision
        self.use_fallbacks = use_fallbacks
        self.name = f"anthropic:{model}"

    # -- conversion -----------------------------------------------------------------
    @staticmethod
    def _to_api(messages: list[Message]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        pending_results: list[dict[str, Any]] = []

        def flush() -> None:
            if pending_results:
                out.append({"role": "user", "content": list(pending_results)})
                pending_results.clear()

        for m in messages:
            if m.role == "tool":
                pending_results.append({
                    "type": "tool_result", "tool_use_id": m.tool_call_id,
                    "content": m.content, "is_error": m.is_error,
                })
                continue
            flush()
            if m.role == "assistant":
                # Replay the exact content blocks (keeps thinking blocks valid).
                content = m.raw if m.raw is not None else [{"type": "text", "text": m.content}]
                out.append({"role": "assistant", "content": content})
            else:
                blocks: list[dict[str, Any]] = [
                    {"type": "image", "source": {
                        "type": "base64", "media_type": "image/png",
                        "data": base64.standard_b64encode(img).decode()}}
                    for img in m.images
                ]
                blocks.append({"type": "text", "text": m.content or "."})
                out.append({"role": "user", "content": blocks})
        flush()
        return out

    def chat(self, messages: list[Message], *, system: str = "",
             tools: list[ToolSpec] | None = None) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 16000,
            "system": system,
            "messages": self._to_api(messages),
            "thinking": {"type": "adaptive"},
        }
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        if tools:
            kwargs["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.parameters}
                for t in tools
            ]
        try:
            if self.use_fallbacks:
                resp = self.client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
            else:
                resp = self.client.messages.create(**kwargs)
        except self._anthropic.APIConnectionError as exc:
            raise LLMError(f"Claude unreachable: {exc}") from exc
        except self._anthropic.APIStatusError as exc:
            raise LLMError(f"Claude error {exc.status_code}: {exc.message}") from exc

        if resp.stop_reason == "refusal":
            return LLMResponse(text="I can't help with that request.", stop_reason="refusal",
                               model=resp.model)
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(id=b.id, name=b.name, arguments=dict(b.input))
                 for b in resp.content if b.type == "tool_use"]
        raw = [b.model_dump(exclude_none=True) for b in resp.content]
        return LLMResponse(text=text, tool_calls=calls, stop_reason=resp.stop_reason or "",
                           model=resp.model, raw=raw)
