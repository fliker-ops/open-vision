import datetime as dt

import pytest

from openvision.fastpath import match
from openvision.llm.base import LLMError, LLMResponse, Message, ToolCall
from openvision.llm.ollama_provider import OllamaProvider
from openvision.llm.openai_provider import OpenAICompatProvider
from openvision.llm.router import LLMRouter
from openvision.memory.store import MemoryStore
from openvision.proactive.engine import ProactiveEngine, Suggestion
from tests.conftest import ScriptedLLM


class Failing(ScriptedLLM):
    def chat(self, *a, **k):  # type: ignore[no-untyped-def]
        raise LLMError("offline")


def test_router_falls_back_and_respects_privacy() -> None:
    local = Failing([], local=True, name="local")
    cloud = ScriptedLLM([LLMResponse("from cloud")], local=False, name="cloud")
    router = LLMRouter([cloud, local], "local_first")
    assert [p.name for p in router.providers] == ["local", "cloud"]
    assert router.chat([Message("user", "hi")]).text == "from cloud"
    assert router.last_used == "cloud"
    with pytest.raises(LLMError):
        LLMRouter([cloud, local], "local_only").chat([Message("user", "hi")])


def test_router_sends_images_only_to_vision_models() -> None:
    text_only = ScriptedLLM([], vision=False, name="text")
    seeing = ScriptedLLM([LLMResponse("I see a terminal")], vision=True, name="vl")
    router = LLMRouter([text_only, seeing])
    assert router.chat([Message("user", "?", images=[b"png"])]).text == "I see a terminal"
    assert text_only.calls == []


def test_openai_message_conversion() -> None:
    msgs = [Message("user", "hola", images=[b"x"]),
            Message("assistant", "", tool_calls=[ToolCall("c1", "calc", {"a": 1})]),
            Message("tool", "2", tool_call_id="c1")]
    out = OpenAICompatProvider._to_api(msgs, "sys")
    assert out[0] == {"role": "system", "content": "sys"}
    assert out[1]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert out[2]["tool_calls"][0]["function"]["arguments"] == '{"a": 1}'
    assert out[3] == {"role": "tool", "tool_call_id": "c1", "content": "2"}


def test_ollama_message_conversion() -> None:
    out = OllamaProvider._to_api([Message("user", "mira", images=[b"abc"])], "sys")
    assert out[1]["images"] == ["YWJj"]


def test_anthropic_conversion_groups_tool_results() -> None:
    pytest.importorskip("anthropic")
    from openvision.llm.anthropic_provider import AnthropicProvider

    msgs = [Message("user", "hola"),
            Message("assistant", "", raw=[{"type": "tool_use", "id": "a", "name": "x",
                                           "input": {}}]),
            Message("tool", "r1", tool_call_id="a"), Message("tool", "r2", tool_call_id="b")]
    out = AnthropicProvider._to_api(msgs)
    assert [m["role"] for m in out] == ["user", "assistant", "user"]
    assert [b["tool_use_id"] for b in out[2]["content"]] == ["a", "b"]


@pytest.mark.parametrize(("text", "start"), [
    ("¿Qué hora es?", "Son las"), ("que dia es hoy", "Hoy es"), ("what time is it", "It's")])
def test_fastpath(text, start) -> None:
    lang = "en" if text.startswith("what") else "es"
    assert match(text, lang, dt.datetime(2026, 12, 16, 10, 30)).reply.startswith(start)
    assert match("créame un juego", "es") is None


def test_memory_facts_and_feedback() -> None:
    m = MemoryStore()
    m.remember("Editor", "VS Code", ["dev"])
    m.remember("editor", "Neovim")  # same key, case-insensitive update
    assert [f.value for f in m.search_facts("editor")] == ["Neovim"]
    m.record_feedback("x", False)
    m.record_feedback("x", True)
    assert m.acceptance_rate("x") == 0.5


def test_proactive_rules_cooldown_and_muting(cfg) -> None:
    mem = MemoryStore()
    eng = ProactiveEngine(cfg, mem, rules=[lambda s: [Suggestion("disk", "Disco", "lleno", 2)]],
                          system_probe=lambda: {})
    noon = dt.datetime.now().replace(hour=12)
    assert [s.id for s in eng.suggest(noon, include_llm=False)] == ["disk"]
    assert eng.suggest(noon, include_llm=False) == []  # shown in the last 24 h
    assert eng.suggest(noon.replace(hour=2), include_llm=False) == []  # quiet hours


def test_builtin_rules(cfg) -> None:
    (cfg.workspace / "game").mkdir(parents=True)
    (cfg.workspace / "game" / "main.py").write_text("print(1)")
    mem = MemoryStore()
    for _ in range(3):
        mem.log_event("tool", name="run_python", ok=False)
    eng = ProactiveEngine(cfg, mem, system_probe=lambda: {"disk_free_gb": 3.2,
                                                          "battery_percent": 9,
                                                          "plugged_in": False})
    ids = {s.id for s in eng.suggest(dt.datetime.now().replace(hour=15), include_llm=False,
                                     limit=10)}
    assert {"low_disk", "low_battery", "failing_run_python", "git_game"} <= ids
