"""Write site/tools.json (the website's tool catalog) from the registry.

Run: python scripts/gen_site_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

from openvision import __version__
from openvision.tools import default_registry

# Spanish name, one-line summary and an example request for each toolkit.
KITS = {
    "files": ("Archivos", "Crea, lee y lista archivos en tu carpeta de trabajo.",
              "Créame un archivo notas.txt con la lista del súper"),
    "code": ("Código e instalaciones",
             "Escribe, revisa y ejecuta programas; instala paquetes con tu permiso.",
             "Créame un juego de snake en Python y ábrelo"),
    "screen": ("Pantalla", "Toma capturas y entiende lo que estás viendo.",
               "¿Qué significa este error que tengo en pantalla?"),
    "system": ("Escritorio", "Abre apps, enlaces y carpetas.", "Abre la carpeta de descargas"),
    "web": ("Web", "Busca en internet y lee páginas.", "Busca las noticias de hoy sobre IA"),
    "memory_tools": ("Memoria y recordatorios",
                     "Recuerda datos tuyos y te avisa a la hora que digas.",
                     "Recuérdame a las 6 que llame a mi mamá"),
    "meta": ("Descubrir herramientas", "Encuentra la herramienta correcta para cada pedido.",
             "¿Qué herramientas tienes para trabajar con CSV?"),
    "text_tools": ("Texto", "Cuenta, limpia, transforma y compara textos.",
                   "Pon este texto en formato título"),
    "math_tools": ("Matemáticas y finanzas", "Cálculos, unidades, préstamos e intereses.",
                   "¿Cuánto pago al mes por un préstamo de $5,000 al 12 % a 3 años?"),
    "time_tools": ("Fechas y zonas horarias",
                   "Diferencias de fechas, husos horarios y calendarios.",
                   "¿Qué hora es en Tokio?"),
    "crypto_tools": ("Codificación y seguridad", "Hashes, base64, contraseñas seguras y UUID.",
                     "Genérame una contraseña segura de 20 caracteres"),
    "data_tools": ("Datos (JSON, CSV, TOML)", "Lee, valida, convierte y resume datos.",
                   "Convierte ventas.csv a JSON"),
    "file_ops": ("Gestión de archivos", "Copia, mueve, busca y comprime archivos.",
                 "Busca los archivos más grandes de mi carpeta de trabajo"),
    "dev_tools": ("Desarrollo y git", "Estado de git, diffs, commits y utilidades de programador.",
                  "¿Qué cambios tengo sin guardar en git?"),
    "net_tools": ("Red", "Revisa conexiones, DNS y direcciones.",
                  "¿Tengo internet? Revisa google.com"),
    "sys_tools": ("Monitor del sistema", "CPU, RAM, disco, batería y procesos.",
                  "¿Cuánta RAM y disco estoy usando?"),
    "productivity": ("Productividad", "Notas, tareas, temporizadores y listas.",
                     "Agrega «estudiar inglés» a mis tareas de hoy"),
    "knowledge": ("Conocimiento en vivo", "Clima, Wikipedia, tipos de cambio y más.",
                  "¿Cómo está el clima en San Salvador?"),
    "ai_tools": ("Escritura y código con IA", "Resume, traduce, explica y revisa código.",
                 "Resume este documento en 5 puntos"),
    "media_tools": ("Imágenes y multimedia", "Redimensiona, convierte e inspecciona imágenes.",
                    "Reduce esta foto a 800 píxeles de ancho"),
}
RISK = {0: "safe", 1: "confirm", 2: "danger"}


def example_call(name: str, params: dict) -> str:
    props = params.get("properties", {})
    req = params.get("required", list(props))
    parts = []
    for p in req[:3]:
        t = props.get(p, {}).get("type", "string")
        v = {"string": '"…"', "integer": "10", "number": "1.5", "boolean": "true",
             "array": "[…]", "object": "{…}"}.get(t, '"…"')
        parts.append(f"{p}={v}")
    return f"{name}({', '.join(parts)})"


def build() -> dict:
    reg = default_registry(load_plugins=False)
    kits = []
    for kit, tools in reg.toolkits().items():
        title, summary, ask = KITS.get(kit, (kit, "", ""))
        items = []
        for t in tools:
            props = t.parameters.get("properties", {})
            required = set(t.parameters.get("required", []))
            items.append({
                "name": t.name,
                "description": t.description.strip(),
                "risk": RISK[int(t.risk)],
                "params": [{"name": k, "type": v.get("type", "any"), "required": k in required,
                            "description": v.get("description", "")} for k, v in props.items()],
                "call": example_call(t.name, t.parameters),
            })
        kits.append({"id": kit, "title": title, "summary": summary, "ask": ask, "tools": items})
    return {"version": __version__, "total": len(reg), "kits": kits}


if __name__ == "__main__":
    out = Path(__file__).parents[1] / "site" / "tools.json"
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out}")
