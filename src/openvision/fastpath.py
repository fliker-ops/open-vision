"""Instant local answers for common commands, no model call needed (works offline)."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass

DAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "septiembre", "octubre", "noviembre", "diciembre"]


@dataclass
class FastResult:
    reply: str
    action: str | None = None
    argument: str | None = None


def _time(now: dt.datetime, lang: str) -> str:
    return f"Son las {now:%H:%M}." if lang == "es" else f"It's {now:%H:%M}."


def _date(now: dt.datetime, lang: str) -> str:
    if lang == "es":
        return f"Hoy es {DAYS_ES[now.weekday()]} {now.day} de {MONTHS_ES[now.month - 1]} de " \
               f"{now.year}."
    return f"Today is {now:%A, %B %d, %Y}."


# "ábrelo", "ejecútalo", "abre el juego", "run it"… right after Vision built something.
RUN_LAST = re.compile(
    r"^(visi[oó]n,?\s+)?(por favor\s+)?("
    r"(á|a)brel[oa]|ejec[uú]tal[oa]|c[oó]rrel[oa]|in[ií]cial[oa]|j[uú]egal[oa]|pru[eé]bal[oa]|"
    r"(abre|ejecuta|corre|inicia)( el| mi)? (juego|programa|app|aplicaci[oó]n)|"
    r"(open|run|start|launch|play) (it|the (game|program|app))( now)?)"
    r"(\s+por favor|\s+please)?$", re.I)

RULES: list[tuple[re.Pattern[str], Callable[[re.Match[str], dt.datetime, str], FastResult]]] = [
    (re.compile(r"^(qu[eé] hora es|dime la hora|what time is it)\??$", re.I),
     lambda m, now, lang: FastResult(_time(now, lang))),
    (re.compile(r"^(qu[eé] (d[ií]a|fecha) es hoy|what('s| is) (the )?date( today)?)\??$", re.I),
     lambda m, now, lang: FastResult(_date(now, lang))),
    (re.compile(r"^(abre|open|abrir)\s+(https?://\S+)$", re.I),
     lambda m, now, lang: FastResult("Abriendo." if lang == "es" else "Opening.", "open_url",
                                     m.group(2))),
    (RUN_LAST, lambda m, now, lang: FastResult(
        "Abriendo tu programa." if lang == "es" else "Starting your program.", "run_last")),
    (re.compile(r"^(busca|search( for)?)\s+(.+?)\s+(en|on) (google|internet|la web|the web)$",
                re.I),
     lambda m, now, lang: FastResult("Buscando." if lang == "es" else "Searching.", "open_url",
                                     "https://www.google.com/search?q=" + m.group(3))),
]


def match(text: str, lang: str = "es", now: dt.datetime | None = None) -> FastResult | None:
    cleaned = text.strip().strip("¿¡!.").strip()
    for pattern, build in RULES:
        m = pattern.match(cleaned)
        if m:
            return build(m, now or dt.datetime.now(), lang)
    return None
