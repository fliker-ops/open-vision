"""'créame un juego de snake' then 'ábrelo' starts the program Vision just wrote."""

import json
import threading
import time
import urllib.request

from openvision.assistant import Assistant, is_gui_program
from openvision.fastpath import match
from openvision.llm.base import LLMResponse, ToolCall
from openvision.memory.store import MemoryStore
from openvision.tools import default_registry
from openvision.ui.window_chat import ChatSession, make_server
from tests.conftest import RecordingConfirmer, ScriptedLLM

SNAKE = "def main():\n    print('snake ready')\n\nif __name__ == '__main__':\n    main()\n"


def _assistant(cfg, confirmer, llm):
    return Assistant(cfg, confirmer, llm=llm, memory=MemoryStore(),
                     tools=default_registry(load_plugins=False))


def _build_snake(llm_tail=()):
    return ScriptedLLM([
        LLMResponse("", [ToolCall("1", "write_file",
                                  {"path": "snake/snake.py", "content": SNAKE})], "tool_use"),
        LLMResponse("Tu juego está en snake/snake.py. Dime «ábrelo» para jugar."),
        *llm_tail,
    ])


def test_open_it_phrases() -> None:
    for text in ["ábrelo", "Abrelo", "ábrelo por favor", "Visión, ejecútalo", "abre el juego",
                 "córrelo", "run it", "open the game"]:
        assert (r := match(text)) and r.action == "run_last", text
    for text in ["abre la puerta", "ábrelo mañana a las 5", "abre https://example.com"]:
        r = match(text)
        assert r is None or r.action != "run_last", text


def test_open_it_runs_the_last_program(cfg) -> None:
    confirmer = RecordingConfirmer(True)
    llm = _build_snake()
    a = _assistant(cfg, confirmer, llm)
    a.ask("créame un juego de snake en Python")
    reply = a.ask("ábrelo")
    assert reply.fast
    assert "snake ready" in reply.text
    assert [q[0] for q in confirmer.asked] == ["Run generated code"]
    assert len(llm.calls) == 2  # "ábrelo" needed no model call


def test_open_it_remembers_across_sessions(cfg) -> None:
    a = _assistant(cfg, RecordingConfirmer(True), _build_snake())
    a.ask("créame un juego de snake en Python")
    b = _assistant(cfg, RecordingConfirmer(True), ScriptedLLM([]))
    assert "snake ready" in b.ask("ejecútalo").text


def test_open_it_with_nothing_built(cfg) -> None:
    a = _assistant(cfg, RecordingConfirmer(True), ScriptedLLM([]))
    assert "Todavía no" in a.ask("ábrelo").text


def test_open_it_respects_a_no(cfg) -> None:
    a = _assistant(cfg, RecordingConfirmer(False), _build_snake())
    a.ask("créame un juego de snake en Python")
    assert a.ask("ábrelo").text.startswith("No pude abrir snake.py")


def test_gui_programs_are_detected(tmp_path) -> None:
    game = tmp_path / "g.py"
    game.write_text("import pygame\n")
    tool = tmp_path / "t.py"
    tool.write_text("import json\nprint(1)\n")
    assert is_gui_program(game) and not is_gui_program(tool)


def _call(base, path, token, body=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                 headers={"X-Vision-Token": token,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def test_window_chat_flow_with_permission_buttons(cfg) -> None:
    a = _assistant(cfg, RecordingConfirmer(False), _build_snake())
    session = ChatSession(cfg, assistant=a)
    server = make_server(session, "tok")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        # wrong token is refused
        try:
            urllib.request.urlopen(base + "api/events?after=0&token=nope", timeout=5)
            raise AssertionError("expected 403")
        except urllib.error.HTTPError as exc:
            assert exc.code == 403
        assert _call(base, "api/ask", "tok", {"text": "créame un juego de snake"})["ok"]
        events, seen = [], 0
        deadline = time.time() + 10
        while not any(e["type"] == "idle" for e in events) and time.time() < deadline:
            new = _call(base, f"api/events?after={seen}", "tok")["events"]
            events += new
            seen = len(events)
        kinds = [e["type"] for e in events]
        assert kinds[:3] == ["user", "thinking", "tool"] and "reply" in kinds

        assert _call(base, "api/ask", "tok", {"text": "ábrelo"})["ok"]
        perm, deadline = None, time.time() + 10
        while perm is None and time.time() < deadline:
            new = _call(base, f"api/events?after={seen}", "tok")["events"]
            events += new
            seen = len(events)
            perm = next((e for e in new if e["type"] == "permission"), None)
        assert perm and perm["title"] == "Ejecutar el programa"
        assert _call(base, "api/answer", "tok", {"id": perm["id"], "allow": True})["ok"]
        deadline = time.time() + 10
        while not any(e["type"] == "idle" for e in events[seen - 1:]) and time.time() < deadline:
            new = _call(base, f"api/events?after={seen}", "tok")["events"]
            events += new
            seen = len(events)
        replies = [e["text"] for e in events if e["type"] == "reply"]
        assert "snake ready" in replies[-1]
    finally:
        server.shutdown()
