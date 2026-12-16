"""Regenerate docs/tools.md from the tool registry: python scripts/gen_tools_doc.py"""

from __future__ import annotations

from pathlib import Path

from openvision.tools import default_registry

NAMES = {
    "files": "Files (core)", "code": "Code & installs (core)", "screen": "Screen (core)",
    "system": "Desktop (core)", "web": "Web (core)", "memory_tools": "Memory & reminders (core)",
    "meta": "Tool discovery (core)", "text_tools": "Text", "math_tools": "Math & finance",
    "time_tools": "Dates & time zones", "crypto_tools": "Encoding & security",
    "data_tools": "Data (JSON/CSV/TOML)", "file_ops": "File management",
    "dev_tools": "Developer & git", "net_tools": "Network", "sys_tools": "System monitor",
    "productivity": "Productivity", "knowledge": "Live knowledge",
    "ai_tools": "AI writing & code", "media_tools": "Images & media",
}
ICON = {0: "🟢", 1: "🟡", 2: "🔴"}


def render() -> str:
    reg = default_registry(load_plugins=False)
    out = ["# Tool reference\n",
           f"Open Vision ships **{len(reg)} built-in tools** in {len(reg.toolkits())} toolkits. "
           "This page is generated from the code (`python scripts/gen_tools_doc.py`).\n",
           "Risk levels: 🟢 safe (runs directly) · 🟡 confirm (asks you first) · "
           "🔴 dangerous (you must type *si*).\n"]
    for kit, tools in reg.toolkits().items():
        out.append(f"## {NAMES.get(kit, kit)} ({len(tools)})\n")
        out.append("| Tool | Risk | What it does |\n|---|:-:|---|")
        out += [f"| `{t.name}` | {ICON[int(t.risk)]} | {t.description.replace('|', '/')} |"
                for t in tools]
        out.append("")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    Path(__file__).parents[1].joinpath("docs/tools.md").write_text(render(), encoding="utf-8")
