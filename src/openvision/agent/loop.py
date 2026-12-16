"""The agent loop: model -> tool calls -> permission-gated execution -> model ... -> answer."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from openvision.context import ToolContext
from openvision.llm.base import LLMProvider, Message
from openvision.safety.redaction import redact
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.selection import select_tools

log = logging.getLogger(__name__)
MAX_RESULT_CHARS = 12_000


@dataclass
class ToolTrace:
    name: str
    arguments: dict[str, object]
    result: str
    ok: bool


@dataclass
class AgentResult:
    text: str
    steps: int
    traces: list[ToolTrace] = field(default_factory=list)
    stopped_early: bool = False


class Agent:
    def __init__(self, llm: LLMProvider, tools: ToolRegistry, ctx: ToolContext,
                 system: str, max_steps: int = 12, dynamic_tools: bool = True) -> None:
        self.llm = llm
        self.tools = tools
        self.ctx = ctx
        self.system = system
        self.max_steps = max_steps
        self.dynamic_tools = dynamic_tools

    def _exclude_tags(self) -> set[str]:
        return set() if self.ctx.config.safety.allow_shell else {"shell"}

    def _execute(self, name: str, args: dict[str, object]) -> tuple[str, bool]:
        tool = self.tools.get(name)
        if tool is None:
            return f"Unknown tool '{name}'", False
        self.ctx.emit("tool_start", name=name, arguments=args)
        try:
            result = tool(self.ctx, **args)
            ok = True
        except ToolError as exc:
            result, ok = f"Error: {exc}", False
        except TypeError as exc:
            result, ok = f"Bad arguments for {name}: {exc}", False
        except Exception as exc:  # surface unexpected failures to the model, not a crash
            log.exception("Tool %s crashed", name)
            result, ok = f"Tool crashed: {type(exc).__name__}: {exc}", False
        if self.ctx.permissions.audit:
            self.ctx.permissions.audit.record("tool", name=name,
                                              arguments=json.dumps(args, default=str)[:1000],
                                              ok=ok)
        self.ctx.memory.log_event("tool", name=name, ok=ok)
        self.ctx.emit("tool_end", name=name, ok=ok, result=result[:500])
        return result, ok

    def run(self, history: list[Message]) -> AgentResult:
        messages = list(history)
        if self.ctx.config.safety.redact_secrets:
            for m in messages:
                if m.role == "user":
                    m.content = redact(m.content)
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        selected = select_tools(self.tools, last_user) if self.dynamic_tools else None
        traces: list[ToolTrace] = []
        for step in range(1, self.max_steps + 1):
            only = None if selected is None else selected | self.ctx.activated_tools
            specs = self.tools.specs(exclude_tags=self._exclude_tags(), only=only)
            resp = self.llm.chat(messages, system=self.system, tools=specs)
            messages.append(resp.as_message())
            if not resp.tool_calls:
                history[:] = messages
                return AgentResult(resp.text, step, traces)
            for call in resp.tool_calls:
                result, ok = self._execute(call.name, call.arguments)
                result = redact(result)[:MAX_RESULT_CHARS]
                traces.append(ToolTrace(call.name, call.arguments, result, ok))
                messages.append(Message(role="tool", content=result, tool_call_id=call.id,
                                        is_error=not ok))
        history[:] = messages
        return AgentResult("I stopped after too many steps. Tell me how you'd like to continue.",
                           self.max_steps, traces, stopped_early=True)
