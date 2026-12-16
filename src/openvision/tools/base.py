"""Tool registry: plain Python functions become LLM tools via a decorator.

The JSON schema is derived from type hints, and the first docstring paragraph becomes the
description, so adding a capability is one decorated function.
"""

from __future__ import annotations

import inspect
import typing
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, get_type_hints

from openvision.llm.base import ToolSpec
from openvision.safety.permissions import Risk

if TYPE_CHECKING:
    from openvision.context import ToolContext

_JSON_TYPES: dict[Any, str] = {str: "string", int: "integer", float: "number", bool: "boolean"}


class ToolError(Exception):
    """A tool failed in a way the model should see and recover from."""


@dataclass
class Tool:
    name: str
    description: str
    func: Callable[..., str]
    parameters: dict[str, Any]
    risk: Risk = Risk.SAFE
    tags: set[str] = field(default_factory=set)
    toolkit: str = "misc"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(self.name, self.description, self.parameters)

    def __call__(self, ctx: ToolContext, **kwargs: Any) -> str:
        return self.func(ctx, **kwargs)


def _schema_for(annotation: Any) -> dict[str, Any]:
    origin = typing.get_origin(annotation)
    if origin in (list, tuple, set):
        (item,) = typing.get_args(annotation)[:1] or (str,)
        return {"type": "array", "items": _schema_for(item)}
    if origin is typing.Literal:
        return {"type": "string", "enum": list(typing.get_args(annotation))}
    if origin in (typing.Union, getattr(__import__("types"), "UnionType", None)):
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        return _schema_for(args[0]) if args else {"type": "string"}
    return {"type": _JSON_TYPES.get(annotation, "string")}


def _parse_param_docs(doc: str) -> dict[str, str]:
    """Read ``name: description`` lines from an ``Args:`` section."""
    out: dict[str, str] = {}
    in_args = False
    for line in doc.splitlines():
        stripped = line.strip()
        if stripped.lower() in {"args:", "arguments:", "parameters:"}:
            in_args = True
            continue
        if in_args:
            if not stripped:
                break
            if ":" in stripped:
                name, desc = stripped.split(":", 1)
                out[name.strip()] = desc.strip()
    return out


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool name: {tool.name}")
        self._tools[tool.name] = tool
        return tool

    def tool(self, risk: Risk = Risk.SAFE, name: str | None = None,
             tags: set[str] | None = None,
             toolkit: str | None = None) -> Callable[[Callable[..., str]], Tool]:
        def decorator(func: Callable[..., str]) -> Tool:
            doc = inspect.getdoc(func) or ""
            description = doc.split("\n\n")[0].replace("\n", " ").strip()
            param_docs = _parse_param_docs(doc)
            from openvision.context import ToolContext

            hints = get_type_hints(func, localns={"ToolContext": ToolContext})
            props: dict[str, Any] = {}
            required: list[str] = []
            for pname, param in list(inspect.signature(func).parameters.items())[1:]:
                schema = _schema_for(hints.get(pname, str))
                if pname in param_docs:
                    schema["description"] = param_docs[pname]
                props[pname] = schema
                if param.default is inspect.Parameter.empty:
                    required.append(pname)
            params = {"type": "object", "properties": props, "required": required,
                      "additionalProperties": False}
            kit = toolkit or func.__module__.rsplit(".", 1)[-1]
            return self.register(Tool(name or func.__name__, description, func, params, risk,
                                      tags or set(), kit))

        return decorator

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def specs(self, exclude_tags: set[str] | None = None,
              only: set[str] | None = None) -> list[ToolSpec]:
        ex = exclude_tags or set()
        return [t.spec for t in self._tools.values()
                if not (t.tags & ex) and (only is None or t.name in only)]

    def toolkits(self) -> dict[str, list[Tool]]:
        kits: dict[str, list[Tool]] = {}
        for t in self._tools.values():
            kits.setdefault(t.toolkit, []).append(t)
        return kits

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)
