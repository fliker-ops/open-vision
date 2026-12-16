"""Provider-neutral message and tool types shared by every LLM adapter."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["user", "assistant", "tool"]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class Message:
    role: Role
    content: str = ""
    images: list[bytes] = field(default_factory=list)  # PNG bytes
    tool_calls: list[ToolCall] = field(default_factory=list)  # role == "assistant"
    tool_call_id: str | None = None  # role == "tool"
    is_error: bool = False
    # Adapter-specific raw content to replay verbatim (e.g. Claude thinking blocks).
    raw: Any = None


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema (type: object)


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"
    model: str = ""
    raw: Any = None

    def as_message(self) -> Message:
        return Message(role="assistant", content=self.text, tool_calls=list(self.tool_calls),
                       raw=self.raw)


class LLMError(RuntimeError):
    """Raised by adapters when a backend is unreachable or returns an error."""


class LLMProvider(abc.ABC):
    name: str = "provider"
    supports_vision: bool = False
    is_local: bool = False

    @abc.abstractmethod
    def chat(
        self,
        messages: list[Message],
        *,
        system: str = "",
        tools: list[ToolSpec] | None = None,
    ) -> LLMResponse: ...

    def available(self) -> bool:  # pragma: no cover - network dependent
        return True
