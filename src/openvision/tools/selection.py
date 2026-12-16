"""Dynamic tool loading.

Sending 150+ tool schemas on every request is slow and confuses small local models. Vision
always sends the *core* toolkits, adds toolkits whose keywords appear in the request
(Spanish and English), and gives the model ``find_tools`` to switch on anything else.
"""

from __future__ import annotations

import re
import unicodedata

from openvision.tools.base import ToolRegistry

CORE_TOOLKITS = {"files", "code", "screen", "system", "web", "memory_tools", "meta"}

KEYWORDS: dict[str, list[str]] = {
    "text_tools": ["texto", "text", "palabra", "word", "mayuscula", "upper", "regex", "linea",
                   "line", "slug", "correo", "email", "reemplaza", "replace", "diff"],
    "math_tools": ["calcula", "calculate", "cuanto es", "how much", "convierte", "convert",
                   "porcentaje", "percent", "promedio", "average", "primo", "prime", "interes",
                   "interest", "prestamo", "loan", "imc", "bmi", "romano", "roman", "raiz",
                   "ecuacion", "equation", "binario", "binary", "estadistica"],
    "time_tools": ["fecha", "date", "dias", "days", "zona horaria", "timezone", "hora en",
                   "time in", "timestamp", "edad", "age", "semana", "week", "cuenta regresiva"],
    "crypto_tools": ["base64", "hash", "sha", "md5", "contrasena", "password", "uuid", "jwt",
                     "codifica", "encode", "decodifica", "decode", "hex"],
    "data_tools": ["json", "csv", "toml", "datos", "data", "tabla", "table"],
    "file_ops": ["copia", "copy", "mueve", "move", "borra", "delete", "elimina", "carpeta",
                 "folder", "zip", "comprime", "descomprime", "busca en", "grep", "duplicad",
                 "archivo", "file", "renombra", "rename"],
    "dev_tools": ["git", "commit", "rama", "branch", "repositorio", "repo", "venv", "pip",
                  "test", "pytest", "proyecto", "project", "todo", "fixme", "gitignore",
                  "readme", "licencia", "license", "requirements", "funciones", "clases"],
    "net_tools": ["ping", "dns", "ip", "puerto", "port", "url", "descarga", "download",
                  "sitio", "website", "ssl", "certificado", "http", "internet", "red"],
    "sys_tools": ["proceso", "process", "cpu", "ram", "memoria", "memory", "disco", "disk",
                  "bateria", "battery", "portapapeles", "clipboard", "notifica", "notify",
                  "variable de entorno", "env", "uptime", "encendido"],
    "productivity": ["tarea", "task", "pendiente", "nota", "note", "pomodoro", "temporizador",
                     "timer", "diario", "journal", "habito", "habit", "lista", "list",
                     "compras", "shopping"],
    "knowledge": ["clima", "weather", "tiempo hace", "wikipedia", "moneda", "currency", "dolar",
                  "euro", "define", "significa", "meaning", "noticias", "news", "hacker news",
                  "github", "estrellas"],
    "ai_tools": ["traduce", "translate", "resume", "summarize", "explica", "explain",
                 "corrige", "proofread", "ideas", "brainstorm", "reescribe", "rewrite",
                 "docstring", "commit message", "tono", "tone"],
    "media_tools": ["imagen", "image", "foto", "photo", "redimensiona", "resize", "png", "jpg",
                    "miniatura", "thumbnail", "color", "audio", "wav", "grises", "grayscale",
                    "paleta", "palette"],
}


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def select_tools(registry: ToolRegistry, request: str, max_extra_kits: int = 4) -> set[str]:
    text = _norm(request)
    kits = registry.toolkits()
    chosen = set(CORE_TOOLKITS)
    scored: list[tuple[int, str]] = []
    for kit, words in KEYWORDS.items():
        hits = sum(1 for w in words if re.search(rf"\b{re.escape(_norm(w))}", text))
        if hits:
            scored.append((hits, kit))
    for _, kit in sorted(scored, reverse=True)[:max_extra_kits]:
        chosen.add(kit)
    return {t.name for kit in chosen for t in kits.get(kit, [])}


def search_tools(registry: ToolRegistry, query: str, limit: int = 12) -> list[str]:
    words = [w for w in re.findall(r"\w+", _norm(query)) if len(w) > 2]
    scored = []
    for t in registry.all():
        hay = _norm(f"{t.name.replace('_', ' ')} {t.description} {t.toolkit}")
        score = sum(hay.count(w) * (3 if w in t.name else 1) for w in words)
        if score:
            scored.append((score, t.name))
    return [name for _, name in sorted(scored, reverse=True)[:limit]]
