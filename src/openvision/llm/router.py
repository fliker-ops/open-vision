"""Ordered fallback across providers, with a privacy policy and a separate vision pool."""

from __future__ import annotations

import logging

from openvision.config import LLMConfig, ProviderConfig
from openvision.llm.base import LLMError, LLMProvider, LLMResponse, Message, ToolSpec

log = logging.getLogger(__name__)


def build_provider(cfg: ProviderConfig) -> LLMProvider:
    if cfg.kind == "ollama":
        from openvision.llm.ollama_provider import OllamaProvider

        return OllamaProvider(cfg.model, cfg.base_url or "http://127.0.0.1:11434",
                              vision=cfg.vision, timeout=cfg.timeout)
    if cfg.kind == "claude-code":
        from openvision.llm.claude_code_provider import ClaudeCodeProvider

        return ClaudeCodeProvider(cfg.model, vision=cfg.vision, timeout=max(cfg.timeout, 180.0))
    if cfg.kind == "anthropic":
        from openvision.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(cfg.model, cfg.api_key_env, cfg.effort, cfg.vision, cfg.timeout)
    from openvision.llm.openai_provider import OpenAICompatProvider

    return OpenAICompatProvider(cfg.model, cfg.base_url or "https://openrouter.ai/api/v1",
                                cfg.api_key_env, cfg.vision, cfg.timeout)


class LLMRouter(LLMProvider):
    """Tries each provider in order until one answers.

    ``local_only`` drops cloud providers entirely; ``cloud_first`` moves them to the front.
    Requests that carry images are only sent to vision-capable providers.
    """

    name = "router"

    def __init__(self, providers: list[LLMProvider], privacy_mode: str = "local_first") -> None:
        if privacy_mode == "local_only":
            providers = [p for p in providers if p.is_local]
        elif privacy_mode == "cloud_first":
            providers = sorted(providers, key=lambda p: p.is_local)
        else:
            providers = sorted(providers, key=lambda p: not p.is_local)
        self.providers = providers
        self.supports_vision = any(p.supports_vision for p in providers)
        self.last_used: str | None = None

    @classmethod
    def from_config(cls, cfg: LLMConfig) -> LLMRouter:
        built: list[LLMProvider] = []
        for pc in [*cfg.providers, *cfg.vision_providers]:
            try:
                built.append(build_provider(pc))
            except LLMError as exc:
                log.warning("Skipping provider %s: %s", pc.model, exc)
        return cls(built, cfg.privacy_mode)

    def chat(self, messages: list[Message], *, system: str = "",
             tools: list[ToolSpec] | None = None) -> LLMResponse:
        needs_vision = any(m.images for m in messages)
        candidates = [p for p in self.providers if p.supports_vision or not needs_vision]
        if not candidates:
            raise LLMError("No provider configured" + (" with vision" if needs_vision else ""))
        errors: list[str] = []
        for provider in candidates:
            try:
                resp = provider.chat(messages, system=system, tools=tools)
                self.last_used = provider.name
                return resp
            except LLMError as exc:
                log.info("Provider %s failed: %s", provider.name, exc)
                errors.append(f"{provider.name}: {exc}")
        raise LLMError("All providers failed:\n  " + "\n  ".join(errors))
