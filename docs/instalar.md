# Instalar Open Vision

Cinco pasos, unos diez minutos. Funciona en Windows, macOS y Linux.

## 1. Instala Python 3.11 o más nuevo, y Git

| Sistema | Cómo |
|---|---|
| **Windows** | Instala Python desde [python.org](https://www.python.org/downloads/) y marca **"Add python.exe to PATH"** en el instalador. Instala [Git para Windows](https://git-scm.com/download/win). O en una terminal: `winget install Python.Python.3.12 Git.Git` |
| **macOS** | `brew install python@3.12 git` (necesita [Homebrew](https://brew.sh)) |
| **Linux (Debian/Ubuntu)** | `sudo apt install python3 python3-venv python3-pip git libportaudio2` |

Para comprobar: `python --version` (o `python3 --version`) debe decir 3.11, 3.12 o 3.13. Con Python más nuevo (3.14 en adelante) pueden faltar paquetes de voz ya listos: en Fedora usa `sudo dnf install python3.13` y `python3.13 -m venv .venv`.

## 2. Instala Open Vision

```bash
python -m venv vision-env
# Windows:      vision-env\Scripts\activate
# macOS/Linux:  source vision-env/bin/activate
pip install "open-vision-ai[all]"
```

`[all]` trae voz, pantalla, el ojo, Claude y el servidor MCP. Si solo vas a escribir (sin
micrófono), `open-vision-ai[claude,screen]` es más liviano.

> ¿Ya usas [uv](https://docs.astral.sh/uv/)? `uv tool install "open-vision-ai[all]"` hace los pasos 1 y 2 en una línea.

## 3. Elige el cerebro

Escoge **uno**:

* **Claude** (las mejores respuestas): saca una API key en [console.anthropic.com](https://console.anthropic.com) y guárdala:
  * Windows (PowerShell): `setx ANTHROPIC_API_KEY "sk-ant-..."` y abre una terminal nueva
  * macOS/Linux: `export ANTHROPIC_API_KEY="sk-ant-..."` (agrégalo a `~/.bashrc` o `~/.zshrc`)
  * ¿Tienes el plan Pro o Max de Claude? Instala Claude Code (`curl -fsSL https://claude.ai/install.sh | bash`), corre `claude` una vez para iniciar sesión y luego `vision use-claude-plan`. No necesitas clave de API.
* **100 % local y gratis**: instala [Ollama](https://ollama.com) y luego
  `ollama pull qwen3:8b` y `ollama pull qwen2.5vl:7b`. Necesita unos 8 GB de RAM libre.

## 4. Primera vez

```bash
vision init                  # crea ~/.openvision/config.toml, pregunta en qué monitor va el ojo y revisa todo
vision voice enroll --owner  # lee 6 frases para que Visión aprenda tu voz
```

`vision init` termina con una revisión (`vision doctor`). Lo que salga en rojo te dice qué falta.

## 5. Háblale

```bash
vision listen    # manos libres: "Visión, créame un juego de snake en Python"
vision app       # para escribir en vez de hablar, en una ventana tipo terminal
vision chat      # lo mismo, dentro de tu terminal
```

## Usarlo desde Claude Code o Claude Desktop

```bash
claude mcp add open-vision -- vision mcp   # Claude Code
vision connect-claude                      # muestra la configuración para Claude Desktop
```

## ¿Problemas?

| Lo que ves | Solución |
|---|---|
| `vision: command not found` | Vuelve a activar el entorno (paso 2) o abre una terminal nueva |
| No encuentra `git` al instalar | Instala Git (paso 1) |
| Sin micrófono / `PortAudio library not found` | Linux: `sudo apt install libportaudio2`. Revisa el micrófono en la configuración del sistema |
| En Linux no abre la ventana del ojo | `sudo apt install python3-gi gir1.2-webkit2-4.1` |
| Claude dice que falta la key | Abre una terminal nueva después de `setx` |

¿Sigues atascado? [Abre un issue](https://github.com/fliker-ops/open-vision/issues/new/choose) con lo que muestra `vision doctor`.
