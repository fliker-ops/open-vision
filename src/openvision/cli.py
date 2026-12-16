"""``vision`` command-line interface."""

from __future__ import annotations

import logging
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.table import Table

from openvision import __version__
from openvision.config import AppConfig, default_config_path, load_config

app = typer.Typer(add_completion=False, no_args_is_help=False, rich_markup_mode="rich",
                  help="👁  Open Vision — your private, voice-locked, screen-aware assistant.")
voice_app = typer.Typer(help="Enroll and manage the voices Vision listens to.")
app.add_typer(voice_app, name="voice")
face_app = typer.Typer(help="Vision's animated eye: show it, pick its monitor and position.")
app.add_typer(face_app, name="face")

ConfigOpt = Annotated[Path | None, typer.Option("--config", "-c", help="Path to config.toml")]


def _cfg(path: Path | None) -> AppConfig:
    return load_config(path)


def _assistant(cfg: AppConfig, extra_listeners: list | None = None):  # type: ignore[no-untyped-def]
    from openvision.assistant import Assistant
    from openvision.ui.console import RichConfirmer, on_event

    return Assistant(cfg, RichConfirmer(), listeners=[on_event, *(extra_listeners or [])])


def _rich_ask(prompt: str, choices: list[str], default: str) -> str:
    from rich.prompt import Prompt

    from openvision.ui.console import console

    console.print(f"[bold cyan]{prompt}[/]")
    return Prompt.ask("›", choices=choices, default=default)


def _start_face(cfg: AppConfig, enabled: bool = True):  # type: ignore[no-untyped-def]
    """Start the eye on the configured monitor; first run asks which monitor to use."""
    if not enabled:
        return None
    from openvision.face.launcher import run_wizard, start_face
    from openvision.face.settings import FaceSettings

    settings = FaceSettings.load(cfg.data_dir)
    if settings is None:
        settings = run_wizard(cfg.data_dir, _rich_ask)
    return start_face(cfg.data_dir, settings)


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context, verbose: bool = typer.Option(False, "--verbose", "-v"),
         version: bool = typer.Option(False, "--version")) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.WARNING)
    if version:
        typer.echo(__version__)
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        ctx.invoke(chat)


@app.command()
def init(force: bool = typer.Option(False, help="Overwrite an existing config")) -> None:
    """Create ~/.openvision/config.toml from the example and detect your setup."""
    from openvision.ui.console import console

    target = default_config_path()
    if target.exists() and not force:
        console.print(f"[yellow]{target} already exists (use --force to replace it).[/]")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        example = Path(__file__).with_name("config.example.toml")
        target.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        console.print(f"[green]Created {target}[/]")
    from openvision.face.launcher import run_wizard

    console.print("\n[bold]👁  Configuremos la cara de Visión[/]")
    settings = run_wizard(load_config().data_dir, _rich_ask)
    console.print(f"[green]La cara aparecerá en el monitor {settings.monitor} "
                  f"({settings.position}). Cámbialo cuando quieras con `vision face setup`.[/]\n")
    doctor()


@app.command()
def doctor(config: ConfigOpt = None) -> None:
    """Check models, voice, screen capture and optional features."""
    import importlib.util

    from openvision.llm.router import build_provider
    from openvision.ui.console import console

    cfg = _cfg(config)
    table = Table(title="Open Vision doctor", show_lines=False)
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Hint", style="dim")

    def row(name: str, ok: bool, hint: str = "") -> None:
        table.add_row(name, "[green]ok[/]" if ok else "[red]missing[/]", "" if ok else hint)

    row("Python ≥ 3.11", sys.version_info >= (3, 11), "Install Python 3.11+")
    for pc in [*cfg.llm.providers, *cfg.llm.vision_providers]:
        try:
            ok = build_provider(pc).available()
            hint = "ollama serve && ollama pull " + pc.model if pc.kind == "ollama" else \
                "set the API key or run `ant auth login`"
        except Exception as exc:
            ok, hint = False, str(exc)
        row(f"LLM {pc.kind}:{pc.model}", ok, hint)
    extras = {
        "Claude SDK (anthropic)": ("anthropic", "pip install 'open-vision-ai[claude]'"),
        "Microphone (sounddevice)": ("sounddevice", "pip install 'open-vision-ai[voice]'"),
        "Speech-to-text (faster_whisper)": ("faster_whisper",
                                            "pip install 'open-vision-ai[voice]'"),
        "Text-to-speech (pyttsx3)": ("pyttsx3", "pip install 'open-vision-ai[voice]'"),
        "Pro speaker ID (speechbrain)": ("speechbrain", "pip install 'open-vision-ai[voice-pro]'"),
        "Screen capture (mss)": ("mss", "pip install 'open-vision-ai[screen]'"),
        "System stats (psutil)": ("psutil", "pip install 'open-vision-ai[system]'"),
        "Local API (fastapi)": ("fastapi", "pip install 'open-vision-ai[server]'"),
    }
    for label, (module, hint) in extras.items():
        row(label, importlib.util.find_spec(module) is not None, hint)
    from openvision.voice.profile import ProfileStore

    row("Owner voice enrolled", ProfileStore(cfg.profiles_dir).owner() is not None,
        "vision voice enroll --owner")
    row("git", shutil.which("git") is not None, "vision can install it for you")
    console.print(table)


@app.command("app")
def app_window(config: ConfigOpt = None,
               browser: bool = typer.Option(False, help="Open in the browser instead of a window")
               ) -> None:
    """Chat in a terminal-style window: type instead of talking, with Vision's eye on top."""
    from openvision.ui.window_chat import run_window

    run_window(_cfg(config), browser=browser)


@app.command("ventana", hidden=True)
def ventana(config: ConfigOpt = None, browser: bool = typer.Option(False)) -> None:
    """Alias en español de `vision app`."""
    app_window(config, browser)


@app.command()
def chat(config: ConfigOpt = None,
         face: bool = typer.Option(True, help="Show Vision's animated eye")) -> None:
    """Interactive text chat (type /help for commands)."""
    from openvision.proactive.engine import ProactiveEngine
    from openvision.ui.console import console, print_banner, print_reply

    cfg = _cfg(config)
    print_banner(__version__)
    face_handle = _start_face(cfg, face)
    assistant = _assistant(cfg, [face_handle.on_event] if face_handle else None)
    assistant.scheduler.start()
    engine = ProactiveEngine(cfg, assistant.memory, assistant.llm)
    if cfg.proactive.enabled:
        for s in engine.suggest(include_llm=False):
            console.print(f"[magenta]💡 {s.title}:[/] {s.detail}")
    console.print("[dim]Escribe /help para ver comandos. Ctrl+C para salir.[/]")
    while True:
        try:
            text = console.input("[bold cyan]tú ›[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n👋")
            if face_handle:
                face_handle.close()
            return
        if not text:
            continue
        if text in {"/exit", "/quit", "/salir"}:
            if face_handle:
                face_handle.close()
            return
        if text == "/help":
            console.print("/screen <pregunta> · /suggest · /reset · /memory · /audit · /exit")
            continue
        if text == "/reset":
            assistant.reset()
            console.print("[dim]Conversación nueva.[/]")
            continue
        if text == "/suggest":
            for s in engine.suggest() or []:
                console.print(f"[magenta]💡 {s.title}:[/] {s.detail}")
            continue
        if text == "/memory":
            for f in assistant.memory.search_facts(limit=50):
                console.print(f"• [bold]{f.key}[/]: {f.value}")
            continue
        if text == "/audit":
            for e in assistant.audit.tail(15):
                console.print(e)
            continue
        if text.startswith("/screen"):
            text = "Mira mi pantalla y responde: " + (text[7:].strip() or "¿qué ves?")
        with console.status("[cyan]pensando…[/]"):
            try:
                reply = assistant.ask(text)
            except Exception as exc:
                console.print(f"[red]{exc}[/]")
                continue
        print_reply(reply.text, cfg.assistant_name)


@app.command()
def ask(question: Annotated[str, typer.Argument(help="What to ask or do")],
        config: ConfigOpt = None) -> None:
    """One-shot request, e.g. vision ask "créame un juego de snake en Python"."""
    from openvision.ui.console import print_reply

    cfg = _cfg(config)
    print_reply(_assistant(cfg).ask(question).text, cfg.assistant_name)


@app.command()
def screen(question: Annotated[str, typer.Argument()] = "¿Qué hay en mi pantalla?",
           config: ConfigOpt = None) -> None:
    """Look at your screen and answer a question about it."""
    from openvision.tools.screen import describe_screen
    from openvision.ui.console import print_reply

    cfg = _cfg(config)
    assistant = _assistant(cfg)
    print_reply(describe_screen(assistant.ctx, question), cfg.assistant_name)


@app.command()
def suggest(config: ConfigOpt = None) -> None:
    """Show proactive recommendations right now."""
    from openvision.proactive.engine import ProactiveEngine
    from openvision.ui.console import console

    cfg = _cfg(config)
    assistant = _assistant(cfg)
    items = ProactiveEngine(cfg, assistant.memory, assistant.llm).suggest()
    for s in items:
        console.print(f"[magenta]💡 {s.title}:[/] {s.detail}")
    if not items:
        console.print("[dim]Nada que sugerir por ahora.[/]")


@app.command()
def listen(config: ConfigOpt = None,
           no_lock: bool = typer.Option(False, help="Answer any voice (disables speaker lock)"),
           face: bool = typer.Option(True, help="Show Vision's animated eye")) -> None:
    """Hands-free mode: wake word + owner-only voice control."""
    from openvision.ui.console import console, print_banner, print_reply
    from openvision.voice.audio import EnergyVAD, Microphone, VADConfig
    from openvision.voice.encoders import build_encoder
    from openvision.voice.pipeline import VoicePipeline, VoiceTurn
    from openvision.voice.profile import ProfileStore
    from openvision.voice.stt import WhisperSTT
    from openvision.voice.tts import PrintTTS, Pyttsx3TTS, TextToSpeech
    from openvision.voice.verifier import SpeakerVerifier

    cfg = _cfg(config)
    v = cfg.voice
    print_banner(__version__)
    verifier = None
    if v.speaker_lock and not no_lock:
        profiles = ProfileStore(cfg.profiles_dir).all()
        if not any(p.is_owner for p in profiles):
            console.print("[red]No owner voice enrolled. Run: vision voice enroll --owner[/]")
            raise typer.Exit(1)
        encoder = build_encoder(v.encoder, str(cfg.data_dir / "models"))
        verifier = SpeakerVerifier(encoder, profiles, v.sample_rate, v.adaptive_update)
    face_handle = _start_face(cfg, face)
    assistant = _assistant(cfg, [face_handle.on_event] if face_handle else None)
    assistant.scheduler.start()
    tts: TextToSpeech
    try:
        tts = Pyttsx3TTS(v.tts_rate, cfg.language) if v.tts_enabled else PrintTTS()
    except Exception:
        tts = PrintTTS()
    assistant.ctx.listeners.append(
        lambda e, d: tts.say(d["message"]) if e == "reminder" else None)
    console.print("[dim]Cargando reconocimiento de voz…[/]")
    stt = WhisperSTT(v.stt_model, v.language)

    def handle(command: str) -> str:
        reply = assistant.ask(command).text
        print_reply(reply, cfg.assistant_name)
        return reply

    def show(turn: VoiceTurn) -> None:
        if not turn.accepted:
            console.print(f"[dim]🔇 ignorado ({turn.reason})[/]")
        elif turn.command is not None:
            console.print(f"[bold cyan]🎙 {turn.speaker or 'tú'}:[/] {turn.command}")

    pipeline = VoicePipeline(stt, tts, handle, verifier, v.wake_words, v.require_wake_word,
                             v.sample_rate)
    mic = Microphone(v.sample_rate)
    console.print(f"[green]Escuchando… di “{v.wake_words[0]}” y tu petición.[/]")
    try:
        pipeline.run(EnergyVAD(VADConfig(sample_rate=v.sample_rate)).segment(mic.blocks()), show)
    except KeyboardInterrupt:
        console.print("\n👋")
    finally:
        if face_handle:
            face_handle.close()
        if verifier:
            store = ProfileStore(cfg.profiles_dir)
            for p in verifier.profiles:
                store.save(p)  # persist adaptive improvements


ENROLL_PHRASES = [
    "Hola Visión, esta es mi voz y quiero que la reconozcas solo a mí.",
    "Hoy voy a programar un juego nuevo en Python y después revisar mis correos.",
    "Visión, abre mi proyecto y dime qué archivos cambiaron desde ayer.",
    "El veloz murciélago hindú comía feliz cardillo y kiwi.",
    "Recuérdame en veinte minutos que tengo que tomar agua y estirarme.",
    "Mira mi pantalla y explícame por qué aparece este error.",
    "Me gusta la música tranquila cuando trabajo de noche.",
    "Uno, dos, tres, cuatro, cinco, seis, siete, ocho, nueve, diez.",
]


@voice_app.command("enroll")
def voice_enroll(name: Annotated[str, typer.Option(prompt="Nombre")] = "owner",
                 owner: bool = typer.Option(False, "--owner", help="Mark as the owner"),
                 samples: int = typer.Option(0, help="Phrases to record (default from config)"),
                 seconds: float = typer.Option(4.0), config: ConfigOpt = None) -> None:
    """Teach Vision a voice by reading a few phrases aloud."""
    from openvision.ui.console import console
    from openvision.voice.audio import Microphone
    from openvision.voice.encoders import build_encoder
    from openvision.voice.profile import ProfileStore, VoiceProfile

    cfg = _cfg(config)
    n = samples or max(cfg.voice.min_enroll_samples, 6)
    encoder = build_encoder(cfg.voice.encoder, str(cfg.data_dir / "models"))
    store = ProfileStore(cfg.profiles_dir)
    profile = store.get(name) or VoiceProfile(name, encoder.name, metric=encoder.metric)
    if profile.encoder != encoder.name:
        console.print("[yellow]Encoder changed; starting this profile from scratch.[/]")
        profile = VoiceProfile(name, encoder.name, metric=encoder.metric)
    profile.is_owner = owner or profile.is_owner
    mic = Microphone(cfg.voice.sample_rate)
    console.print(f"Usando el codificador [bold]{encoder.name}[/]. Lee cada frase con tu voz "
                  "normal, en un lugar tranquilo.\n")
    for i in range(n):
        phrase = ENROLL_PHRASES[i % len(ENROLL_PHRASES)]
        console.input(f"[{i + 1}/{n}] Pulsa Enter y lee: [bold]{phrase}[/]")
        audio = mic.record(seconds)
        profile.enroll(encoder.embed(audio, cfg.voice.sample_rate))
        console.print("   [green]✓ grabado[/]")
    store.save(profile)
    q = profile.quality()
    console.print(f"\n[green]Perfil '{name}' guardado[/] · muestras {int(q['samples'])} · "
                  f"consistencia {q['consistency']:.2f} · umbral {q['threshold']:.2f}")
    console.print("[dim]Solo se guardan huellas numéricas, nunca el audio.[/]")


@voice_app.command("test")
def voice_test(seconds: float = 4.0, config: ConfigOpt = None) -> None:
    """Say something and see who Vision thinks is speaking."""
    from openvision.ui.console import console
    from openvision.voice.audio import Microphone
    from openvision.voice.encoders import build_encoder
    from openvision.voice.profile import ProfileStore
    from openvision.voice.verifier import SpeakerVerifier

    cfg = _cfg(config)
    profiles = ProfileStore(cfg.profiles_dir).all()
    verifier = SpeakerVerifier(build_encoder(cfg.voice.encoder, str(cfg.data_dir / "models")),
                               profiles, cfg.voice.sample_rate, adaptive=False)
    console.input("Pulsa Enter y habla…")
    result = verifier.identify(Microphone(cfg.voice.sample_rate).record(seconds))
    style = "green" if result.accepted else "red"
    console.print(f"[{style}]{result.speaker or 'desconocido'}[/] · score {result.score:.3f} · "
                  f"umbral {result.threshold:.3f} {result.reason}")


@voice_app.command("list")
def voice_list(config: ConfigOpt = None) -> None:
    """List enrolled voices."""
    from openvision.ui.console import console
    from openvision.voice.profile import ProfileStore

    table = Table("Name", "Owner", "Encoder", "Samples", "Threshold")
    for p in ProfileStore(_cfg(config).profiles_dir).all():
        q = p.quality()
        table.add_row(p.name, "★" if p.is_owner else "", p.encoder, str(int(q["samples"])),
                      f"{q['threshold']:.3f}")
    console.print(table)


@voice_app.command("remove")
def voice_remove(name: str, config: ConfigOpt = None) -> None:
    """Delete a voice profile."""
    from openvision.voice.profile import ProfileStore

    ok = ProfileStore(_cfg(config).profiles_dir).delete(name)
    typer.echo("Deleted." if ok else "No such profile.")


@face_app.command("show")
def face_show(config: ConfigOpt = None,
              demo: bool = typer.Option(False, help="Cycle through every expression")) -> None:
    """Show the eye on its monitor (Ctrl+C to close)."""
    import time

    from openvision.face.server import STATES
    from openvision.ui.console import console

    cfg = _cfg(config)
    handle = _start_face(cfg)
    if handle is None:
        console.print("[yellow]The face is disabled (vision face set --enabled).[/]")
        return
    console.print(f"[cyan]👁  {handle.server.url}[/] (Ctrl+C para cerrar)")
    order = ["idle", "listening", "thinking", "working", "speaking", "alert", "sleeping"]
    try:
        while handle.process is None or handle.process.poll() is None:
            if demo:
                for state in order:
                    assert state in STATES
                    handle.server.set_state(state)
                    console.print(f"  → {state}")
                    time.sleep(3)
            else:
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        handle.close()


@face_app.command("monitors")
def face_monitors() -> None:
    """List detected monitors."""
    from openvision.face.monitors import list_monitors
    from openvision.ui.console import console

    for m in list_monitors():
        console.print(m.label())


@face_app.command("setup")
def face_setup(config: ConfigOpt = None) -> None:
    """Choose again on which monitor and where the eye appears."""
    from openvision.face.launcher import run_wizard
    from openvision.ui.console import console

    s = run_wizard(_cfg(config).data_dir, _rich_ask)
    console.print(f"[green]Guardado: monitor {s.monitor}, {s.position}, {s.size}px[/]")


@face_app.command("set")
def face_set(monitor: int | None = typer.Option(None, help="Monitor number"),
             position: str | None = typer.Option(None, help="center, top-right, ..., "
                                                             "fullscreen"),
             size: int | None = typer.Option(None, help="Size in pixels"),
             enabled: bool | None = typer.Option(None, "--enabled/--disabled"),
             config: ConfigOpt = None) -> None:
    """Change face settings without the wizard, e.g. vision face set --monitor 2."""
    from openvision.face.settings import POSITIONS, FaceSettings
    from openvision.ui.console import console

    cfg = _cfg(config)
    s = FaceSettings.load(cfg.data_dir) or FaceSettings()
    if monitor is not None:
        s.monitor = monitor
    if position is not None:
        if position not in POSITIONS:
            raise typer.BadParameter(f"position must be one of {', '.join(POSITIONS)}")
        s.position = position  # type: ignore[assignment]
    if size is not None:
        s.size = size
    if enabled is not None:
        s.enabled = enabled
    s.save(cfg.data_dir)
    console.print(f"[green]{s}[/]")


@app.command()
def mcp(toolkits: str = typer.Option("", help="Comma-separated toolkits (default: all)"),
        allow_dangerous: bool = typer.Option(False, help="Expose shell/kill tools (also "
                                                          "needs safety.allow_shell)"),
        face: bool = typer.Option(True, help="Show Vision's eye while Claude uses it"),
        config: ConfigOpt = None) -> None:
    """Run Vision as an MCP server so Claude Desktop / Claude Code can use its tools."""
    from openvision.mcp_server import run_stdio

    kits = {k.strip() for k in toolkits.split(",") if k.strip()} or None
    run_stdio(_cfg(config), kits, allow_dangerous, show_face=face)


CLAUDE_PLAN_BLOCK = """[[llm.providers]]
kind = "claude-code"                  # your Claude Pro/Max plan, through Claude Code
model = "{model}"
vision = true

"""
CLAUDE_PLAN_VISION_BLOCK = """[[llm.vision_providers]]
kind = "claude-code"
model = "{model}"
vision = true

"""


def enable_claude_plan(text: str, model: str = "sonnet") -> str:
    """Put a Claude Code provider first in a config.toml text and prefer the cloud."""
    import re

    if re.search(r'^kind\s*=\s*"claude-code"', text, re.M):
        return text
    block = CLAUDE_PLAN_BLOCK.format(model=model)
    idx = text.find("[[llm.providers]]")
    text = text[:idx] + block + text[idx:] if idx != -1 else text + "\n" + block
    vblock = CLAUDE_PLAN_VISION_BLOCK.format(model=model)
    idx = text.find("[[llm.vision_providers]]")
    text = text[:idx] + vblock + text[idx:] if idx != -1 else text + "\n" + vblock
    if re.search(r"^privacy_mode\s*=", text, re.M):
        text = re.sub(r'^privacy_mode\s*=\s*"[^"]*"', 'privacy_mode = "cloud_first"', text,
                      count=1, flags=re.M)
    return text


@app.command("use-claude-plan")
def use_claude_plan(model: str = typer.Option("sonnet", help="sonnet, opus or haiku")) -> None:
    """Power Vision with your Claude Pro/Max plan through Claude Code (no API key)."""
    from openvision.ui.console import console

    if not shutil.which("claude"):
        console.print("[red]Claude Code no está instalado.[/] Instálalo con:\n"
                      "  curl -fsSL https://claude.ai/install.sh | bash\n"
                      "y corre [bold]claude[/] una vez para iniciar sesión con tu plan.")
        raise typer.Exit(1)
    target = default_config_path()
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        example = Path(__file__).with_name("config.example.toml")
        target.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    text = target.read_text(encoding="utf-8")
    new = enable_claude_plan(text, model)
    if new == text:
        console.print("Vision ya usa tu plan de Claude.")
        return
    target.write_text(new, encoding="utf-8")
    console.print(f"[green]Listo.[/] Vision usará tu plan de Claude ({model}) a través de "
                  f"Claude Code. Configuración: {target}\nPruébalo con: [bold]vision app[/]")


@app.command("connect-claude")
def connect_claude() -> None:
    """Show how to add Vision to Claude Desktop and Claude Code."""
    import json
    import shutil

    from openvision.ui.console import console

    exe = shutil.which("vision") or "vision"
    desktop = {"mcpServers": {"open-vision": {"command": exe, "args": ["mcp"]}}}
    console.print("[bold]Claude Code[/] (one command):")
    console.print(f"  claude mcp add open-vision -- {exe} mcp\n")
    console.print("[bold]Claude Desktop[/]: Settings → Developer → Edit Config, and add:")
    console.print(json.dumps(desktop, indent=2))
    console.print("\nThen restart Claude. Install the skill from "
                  "integrations/claude-skill/open-vision so Claude knows when to use Vision.")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8765, config: ConfigOpt = None) -> None:
    """Run the local HTTP API (bound to localhost, token-protected)."""
    import uvicorn

    from openvision.server.app import create_app
    from openvision.ui.console import RichConfirmer, console

    app_ = create_app(_cfg(config), RichConfirmer())
    console.print(f"Token: [bold]{app_.state.token}[/]  (send as 'Authorization: Bearer …')")
    uvicorn.run(app_, host=host, port=port)


if __name__ == "__main__":
    app()
