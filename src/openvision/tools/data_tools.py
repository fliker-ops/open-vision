"""JSON / CSV / TOML data tools."""

from __future__ import annotations

import contextlib
import csv
import io
import json
import statistics
import tomllib
from typing import TYPE_CHECKING, Any

from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext


def _load_json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ToolError(f"Invalid JSON at line {exc.lineno} col {exc.colno}: {exc.msg}") from exc


def flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def json_path(obj: Any, path: str) -> Any:
    for part in [p for p in path.replace("[", ".").replace("]", "").split(".") if p]:
        if isinstance(obj, list):
            obj = obj[int(part)]
        elif isinstance(obj, dict):
            obj = obj[part]
        else:
            raise ToolError(f"Cannot index into {type(obj).__name__} with '{part}'")
    return obj


def _read_csv(ctx: ToolContext, path: str) -> list[dict[str, str]]:
    text = resolve_in_workspace(ctx, path).read_text(encoding="utf-8-sig")
    dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t|")
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def format_json(ctx: ToolContext, text: str, indent: int = 2) -> str:
        """Pretty-print (or validate) JSON.

        Args:
            text: JSON text.
            indent: Spaces per level (0 = minify).
        """
        obj = _load_json(text)
        if indent == 0:
            return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
        return json.dumps(obj, indent=indent, ensure_ascii=False)

    @reg.tool()
    def json_query(ctx: ToolContext, text: str, path: str) -> str:
        """Extract a value from JSON with a path like "users[0].name".

        Args:
            text: JSON text.
            path: Dot/bracket path.
        """
        try:
            value = json_path(_load_json(text), path)
        except (KeyError, IndexError, ValueError) as exc:
            raise ToolError(f"Path not found: {exc}") from exc
        return json.dumps(value, indent=2, ensure_ascii=False)

    @reg.tool()
    def flatten_json(ctx: ToolContext, text: str) -> str:
        """Flatten nested JSON into "a.b[0].c = value" lines.

        Args:
            text: JSON text.
        """
        return "\n".join(f"{k} = {v!r}" for k, v in flatten(_load_json(text)).items())

    @reg.tool()
    def compare_json(ctx: ToolContext, first: str, second: str) -> str:
        """List keys that were added, removed or changed between two JSON documents.

        Args:
            first: Original JSON.
            second: New JSON.
        """
        a, b = flatten(_load_json(first)), flatten(_load_json(second))
        lines = [f"+ {k} = {b[k]!r}" for k in b.keys() - a.keys()]
        lines += [f"- {k}" for k in a.keys() - b.keys()]
        lines += [f"~ {k}: {a[k]!r} -> {b[k]!r}" for k in a.keys() & b.keys() if a[k] != b[k]]
        return "\n".join(sorted(lines, key=lambda s: s[2:])) or "Identical."

    @reg.tool()
    def csv_preview(ctx: ToolContext, path: str, rows: int = 10) -> str:
        """Show the columns and first rows of a CSV file in the workspace.

        Args:
            path: Relative CSV path.
            rows: Rows to show.
        """
        data = _read_csv(ctx, path)
        if not data:
            return "Empty CSV."
        cols = list(data[0].keys())
        lines = [" | ".join(cols)] + [" | ".join(r.get(c, "") or "" for c in cols)
                                      for r in data[:rows]]
        return f"{len(data)} rows × {len(cols)} columns\n" + "\n".join(lines)

    @reg.tool()
    def csv_column_stats(ctx: ToolContext, path: str, column: str) -> str:
        """Statistics for one numeric CSV column (or value counts if it is text).

        Args:
            path: Relative CSV path.
            column: Column name.
        """
        values = [r.get(column, "") for r in _read_csv(ctx, path)]
        nums = []
        for v in values:
            with contextlib.suppress(ValueError):
                nums.append(float(str(v).replace(",", "")))
        if len(nums) >= max(1, len(values) // 2):
            return (f"count {len(nums)}\nsum {sum(nums):g}\nmean {statistics.fmean(nums):.6g}"
                    f"\nmin {min(nums):g}\nmax {max(nums):g}")
        counts: dict[str, int] = {}
        for v in values:
            counts[v] = counts.get(v, 0) + 1
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:15]
        return "\n".join(f"{k!r}: {n}" for k, n in top)

    @reg.tool()
    def csv_to_json(ctx: ToolContext, path: str, output: str) -> str:
        """Convert a CSV file to a JSON array of objects.

        Args:
            path: Relative CSV path.
            output: Relative path of the JSON to create.
        """
        data = _read_csv(ctx, path)
        resolve_in_workspace(ctx, output).write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return f"Wrote {len(data)} records to {output}"

    @reg.tool()
    def json_to_csv(ctx: ToolContext, path: str, output: str) -> str:
        """Convert a JSON array of objects to CSV.

        Args:
            path: Relative JSON path.
            output: Relative path of the CSV to create.
        """
        data = _load_json(resolve_in_workspace(ctx, path).read_text(encoding="utf-8"))
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ToolError("JSON must be a list of objects")
        cols = list(dict.fromkeys(k for r in data for k in r))
        with resolve_in_workspace(ctx, output).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=cols)
            writer.writeheader()
            writer.writerows(data)
        return f"Wrote {len(data)} rows to {output}"

    @reg.tool()
    def toml_to_json(ctx: ToolContext, text: str) -> str:
        """Convert TOML text to JSON.

        Args:
            text: TOML text.
        """
        try:
            return json.dumps(tomllib.loads(text), indent=2, default=str)
        except tomllib.TOMLDecodeError as exc:
            raise ToolError(f"Invalid TOML: {exc}") from exc

    @reg.tool()
    def sort_json_keys(ctx: ToolContext, text: str) -> str:
        """Recursively sort JSON object keys (stable diffs, tidy configs).

        Args:
            text: JSON text.
        """
        return json.dumps(_load_json(text), indent=2, sort_keys=True, ensure_ascii=False)
