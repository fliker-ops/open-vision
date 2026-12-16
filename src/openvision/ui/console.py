"""Rich terminal UI: banners, permission prompts and live tool activity."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.text import Text

from openvision.safety.permissions import Risk

console = Console()

BANNER = r"""
   ____                    _    ___       _
  / __ \____  ___  ____   | |  / (_)_____(_)___  ____
 / / / / __ \/ _ \/ __ \  | | / / / ___/ / __ \/ __ \
/ /_/ / /_/ /  __/ / / /  | |/ / (__  ) / /_/ / / / /
\____/ .___/\___/_/ /_/   |___/_/____/_/\____/_/ /_/
    /_/
"""

RISK_STYLE = {Risk.SAFE: "green", Risk.CONFIRM: "yellow", Risk.DANGEROUS: "bold red"}


class RichConfirmer:
    """Asks the human. DANGEROUS actions require typing 'yes' / 'si' in full."""

    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        console.print(Panel(Text(detail), title=f"🔐 {title}", border_style=RISK_STYLE[risk],
                            subtitle=f"risk: {risk.name.lower()}"))
        if risk == Risk.DANGEROUS:
            answer = Prompt.ask("Escribe [bold]si[/] para confirmar", default="no")
            return answer.strip().lower() in {"si", "sí", "yes"}
        return Confirm.ask("¿Lo permito?", default=False)


def print_banner(version: str) -> None:
    console.print(Text(BANNER, style="bold cyan"))
    console.print(f"[dim]v{version} · private · voice-locked · screen-aware[/]\n")


def print_reply(text: str, name: str = "Vision") -> None:
    console.print(Panel(Markdown(text or "_(sin respuesta)_"), title=f"👁 {name}",
                        border_style="cyan"))


def on_event(event: str, data: dict[str, Any]) -> None:
    if event == "tool_start":
        console.print(f"  [dim]⚙ {data['name']}…[/]")
    elif event == "tool_end" and not data["ok"]:
        console.print(f"  [red]✗ {data['name']}: {data['result'][:200]}[/]")
    elif event == "file_written":
        console.print(f"  [green]📄 {data['path']}[/]")
    elif event == "reminder":
        console.print(Panel(data["message"], title="⏰ Recordatorio", border_style="magenta"))
