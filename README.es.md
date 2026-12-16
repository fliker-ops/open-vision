<div align="center">

<img src="docs/assets/vision-eye.png" alt="Open Vision" width="560">

# Open Vision

**Un asistente personal de IA privado, que solo obedece tu voz, ve tu pantalla, crea
software por ti, pide permiso antes de tocar tu sistema y te avisa de cosas antes de que
preguntes.**

**[Sitio web, guía de instalación y catálogo de herramientas →](https://fliker-ops.github.io/open-vision/)**

**[Instalar](docs/instalar.md)** · [English](README.md) · [Español](README.es.md) · [Herramientas](docs/tools.md) ·
[Arquitectura](docs/architecture.md) · [Reconocimiento de voz](docs/voice-id.md) ·
[Seguridad](docs/safety.md)

</div>

## Mírala en acción

<div align="center">
<a href="docs/assets/demo.mp4"><img src="docs/assets/demo.gif" alt="Demo de Open Vision" width="720"></a>
<br><sub>▶ <a href="docs/assets/demo.mp4"><b>Ver el video completo (3 minutos)</b></a>: bloqueo por voz, elegir monitor,
crear y jugar un snake, leer la pantalla, 178 herramientas, sugerencias, seguridad y Claude.<br>
Las herramientas, el snake y la verificación de voz se ejecutaron de verdad; las respuestas del modelo están guionizadas y la terminal es una reproducción.</sub>
</div>

---

## Qué hace

* 🎙️ **Solo responde a tu voz.** Aprende tu huella de voz leyendo 6 frases. Si habla otra
  persona, la ignora antes de transcribir o enviar nada. Puedes registrar a tu familia y
  Visión los distingue de ti.
* 👁️ **Ve tu pantalla.** "Visión, ¿qué es este error?" toma una captura y te lo explica.
* 🛠️ **Crea cosas.** "Créame un juego de snake en Python": escribe el proyecto, revisa las
  librerías, **te pregunta antes de instalar** lo que falte, **te pregunta antes de ejecutarlo**
  y corrige los errores que encuentre.
* 🧰 **178 herramientas**: git, archivos, datos, matemáticas, fechas, red, sistema, notas,
  hábitos, clima, traducción, imágenes… Se cargan según lo que pidas, así hasta un modelo
  local pequeño trabaja bien.
* 💡 **Proactivo.** Batería baja, poco disco, algo que sigue fallando, un proyecto sin git:
  Visión te avisa, y aprende qué sugerencias ignoras.
* 🔒 **Seguro.** Permisos por nivel de riesgo, papelera recuperable, carpeta de trabajo
  aislada, ocultación de contraseñas y claves, y un registro de auditoría.
* 🧠 **Cualquier modelo.** Claude (Opus 5.5 por defecto), modelos locales con Ollama, o
  cualquier servidor compatible con OpenAI. Si uno falla, usa el siguiente. Con
  `local_only` nada sale de tu computadora.
* 🤝 **Funciona dentro de Claude.** `vision mcp` convierte a Visión en un servidor MCP y
  trae una skill de Claude: Claude Desktop y Claude Code pueden ver tu pantalla y usar todas
  las herramientas de Visión, y el ojo se ilumina en tu monitor mientras Claude trabaja. Configúralo con `vision connect-claude`.
* ⌨️ **Si te da pena hablar, escríbele.** `vision app` abre un panel HUD con el núcleo de luz, una transcripción tipo terminal y el estado del sistema. Pídele
  un juego de snake y luego escribe *ábrelo* para jugarlo.
* ✨ **Tiene cara.** *El núcleo*: una esfera de luz con anillos en órbita, en el monitor que elijas. Escucha, piensa,
  trabaja y habla contigo, y su color te dice qué está haciendo.

## Instalación

Necesitas Python 3.11 a 3.13. **Guía paso a paso para Windows, macOS y Linux, con soluciones a los problemas comunes: [docs/instalar.md](docs/instalar.md)**

La versión corta:

```bash
pip install "open-vision-ai[all]"
vision init                          # configuración + elegir monitor del ojo + revisión
vision voice enroll --owner          # lee 6 frases para que Visión aprenda tu voz
vision listen                        # manos libres: "Visión, créame un juego de snake"
```

¿Prefieres escribir? `vision app` abre el panel HUD; `vision chat` hace lo mismo dentro de tu terminal. ¿Una sola orden? `vision ask "¿cómo está el clima en San
Salvador?"`.

### Conectarle un cerebro

Visión necesita un modelo para pensar. Elige uno; puedes poner varios y Visión pasa al
siguiente si uno falla.

**1. Tu plan Pro o Max de Claude (sin clave de API).** Visión habla con Claude a través de
[Claude Code](https://claude.com/claude-code), con la cuenta con la que iniciaste sesión.

```bash
curl -fsSL https://claude.ai/install.sh | bash   # instala Claude Code (Windows: ver claude.com/claude-code)
claude                                           # inicia sesión una vez con tu cuenta de Claude y sal con /exit
vision use-claude-plan                           # Visión piensa con tu plan (agrega --model opus para el más fuerte)
vision app
```

Cuenta contra los límites de tu plan, y cada respuesta tarda unos segundos más que con la
API porque Claude Code arranca en cada paso.

**2. Claude con clave de API (pagas por uso).** Crea una clave en
[console.anthropic.com](https://console.anthropic.com) y luego:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."             # Windows: setx ANTHROPIC_API_KEY "sk-ant-..."
vision doctor                                    # comprueba que Claude responde
```

**3. Gratis y 100 % local con Ollama.** Nada sale de tu computadora.

```bash
# instala Ollama desde https://ollama.com y luego:
ollama pull qwen3:8b          # el agente
ollama pull qwen2.5vl:7b      # lee tu pantalla
```

y en `~/.openvision/config.toml` pon `privacy_mode = "local_only"`. Con una tarjeta de video de
8 GB o 16 GB de RAM alcanza; modelos más chicos como `qwen3:4b` sirven en equipos más modestos.

**4. Otros servidores locales o en la nube.** LM Studio, vLLM, llama.cpp, OpenRouter o cualquier
servidor compatible con OpenAI:

```toml
[[llm.providers]]
kind = "openai"
model = "qwen3-8b"                       # el nombre del modelo que muestra tu servidor
base_url = "http://127.0.0.1:1234/v1"    # el de LM Studio por defecto
# api_key_env = "OPENROUTER_API_KEY"     # solo para servicios en la nube
```

**Y al revés: usar Visión desde Claude.** Con tu plan también puedes dejar que Claude Code use
las herramientas de Visión: `claude mcp add --scope user open-vision -- vision mcp`
(ver [Usar Visión desde Claude](#usar-visión-desde-claude)).

## Escríbele en vez de hablarle

`vision app` abre un panel HUD: el núcleo de luz en el centro, a la izquierda una transcripción
que funciona como una terminal y a la derecha el estado del sistema (CPU, RAM, disco, batería,
modelo, tiempo activo). Escribes lo que quieres, ves las
herramientas que usa Visión y apruebas instalaciones o ejecuciones con un clic (o con las teclas
`s` / `n`). Escribe *créame un juego de snake en Python* y luego *ábrelo*: el juego arranca.
Visión recuerda el último programa que creó, aunque cierres y vuelvas a abrir.

<div align="center">
<img src="docs/assets/app.png" alt="Panel HUD de Open Vision" width="760">
</div>

## La cara de Visión

La primera vez que ejecutas `vision init`, Visión te pregunta **en qué monitor** debe aparecer,
en qué posición y de qué tamaño. Puedes cambiarlo cuando quieras:

```bash
vision face monitors                      # ver monitores conectados
vision face setup                         # volver a elegir con el asistente
vision face set --monitor 2 --position center --size 560
vision face show --demo                   # ver todas las expresiones
```

Expresiones: reposo (azul), escuchando (cian), pensando (violeta), trabajando (verde agua),
hablando (pulsos de luz) y atención (rojo).

## Comandos

| Comando | Qué hace |
|---|---|
| `vision init` | Crea la configuración, elige el monitor del ojo y revisa todo |
| `vision app` | Panel HUD: núcleo, transcripción tipo terminal y estado del sistema; los permisos son botones |
| `vision chat` | Chat de texto con el ojo en pantalla (`/screen`, `/suggest`, `/memory`, `/audit`) |
| `vision listen` | Modo voz con palabra de activación y bloqueo por voz |
| `vision ask "…"` | Una orden desde la terminal |
| `vision screen "…"` | Pregunta sobre lo que hay en tu pantalla |
| `vision suggest` | Recomendaciones ahora |
| `vision voice enroll/test/list/remove` | Gestionar huellas de voz |
| `vision face show/setup/set/monitors` | Mostrar el ojo, cambiarlo de monitor o de tamaño |
| `vision mcp` | Servidor MCP para Claude Desktop / Claude Code |
| `vision connect-claude` | Muestra cómo conectarlo a Claude en tu computadora |
| `vision serve` | API local en 127.0.0.1 con token |
| `vision doctor` | Revisa modelos, audio, captura de pantalla y extras |

## Usar Visión desde Claude

```bash
claude mcp add open-vision -- vision mcp      # Claude Code
vision connect-claude                         # te da la configuración de Claude Desktop
```

La skill está en [`integrations/claude-skill/open-vision`](integrations/claude-skill/open-vision/SKILL.md):
cópiala a `~/.claude/skills/` (Claude Code) o comprímela en .zip y súbela en Skills de la app
de Claude. Más detalles en [docs/claude.md](docs/claude.md).

## Privacidad

* Las huellas de voz se guardan como números; **el audio nunca se guarda**.
* La voz de otras personas se descarta antes de transcribirse.
* Memoria, notas, tareas y auditoría viven en tu computadora.
* Las claves, tokens y contraseñas se ocultan antes de llegar a un modelo.

## Licencia

[Apache 2.0](LICENSE) © fliker-ops
