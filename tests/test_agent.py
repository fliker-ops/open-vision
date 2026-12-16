"""End-to-end: "créame un juego de snake" -> write file -> check deps -> ask -> run."""

from openvision.agent.loop import Agent
from openvision.agent.prompts import system_prompt
from openvision.assistant import Assistant
from openvision.llm.base import LLMResponse, Message, ToolCall
from openvision.memory.store import MemoryStore
from openvision.safety.permissions import PermissionManager
from openvision.tools import default_registry
from tests.conftest import RecordingConfirmer, ScriptedLLM

SNAKE = "import curses\n\ndef main():\n    print('snake ready')\n\nmain()\n"


def test_agent_builds_and_runs_a_program(ctx) -> None:
    confirmer = RecordingConfirmer(True)
    ctx.permissions = PermissionManager(confirmer)
    ctx.deps.permissions = ctx.permissions
    llm = ScriptedLLM([
        LLMResponse("", [ToolCall("1", "write_file",
                                  {"path": "snake/snake.py", "content": SNAKE})], "tool_use"),
        LLMResponse("", [ToolCall("2", "check_python_file", {"path": "snake/snake.py"})],
                    "tool_use"),
        LLMResponse("", [ToolCall("3", "run_python", {"path": "snake/snake.py"})], "tool_use"),
        LLMResponse("¡Listo! Tu juego está en snake/snake.py"),
    ])
    agent = Agent(llm, default_registry(load_plugins=False), ctx, system_prompt(ctx.config))
    history = [Message(role="user", content="créame un juego de snake en Python")]
    result = agent.run(history)

    assert result.text.startswith("¡Listo!")
    assert [t.name for t in result.traces] == ["write_file", "check_python_file", "run_python"]
    assert all(t.ok for t in result.traces)
    assert "snake ready" in result.traces[2].result
    assert (ctx.config.workspace / "snake" / "snake.py").read_text() == SNAKE
    # the user was asked exactly once: before running generated code
    assert [a[0] for a in confirmer.asked] == ["Run generated code"]
    # tool results are fed back to the model, paired with their call ids
    tool_msgs = [m for m in history if m.role == "tool"]
    assert [m.tool_call_id for m in tool_msgs] == ["1", "2", "3"]


def test_tool_errors_are_returned_to_the_model(ctx) -> None:
    llm = ScriptedLLM([
        LLMResponse("", [ToolCall("a", "read_file", {"path": "nope.txt"})], "tool_use"),
        LLMResponse("", [ToolCall("b", "no_such_tool", {})], "tool_use"),
        LLMResponse("No encontré el archivo."),
    ])
    agent = Agent(llm, default_registry(load_plugins=False), ctx, "sys")
    result = agent.run([Message(role="user", content="lee nope.txt")])
    assert [t.ok for t in result.traces] == [False, False]
    assert "Unknown tool" in result.traces[1].result


def test_step_limit(ctx) -> None:
    loop = LLMResponse("", [ToolCall("x", "current_datetime", {})], "tool_use")
    llm = ScriptedLLM([loop] * 3)
    agent = Agent(llm, default_registry(load_plugins=False), ctx, "sys", max_steps=3)
    assert agent.run([Message(role="user", content="?")]).stopped_early


def test_shell_tool_hidden_unless_enabled(ctx) -> None:
    llm = ScriptedLLM([LLMResponse("ok")])
    Agent(llm, default_registry(load_plugins=False), ctx, "sys").run(
        [Message(role="user", content="hola")])
    names = {t.name for t in llm.calls[0][2]}
    assert "run_shell" not in names and "write_file" in names


def test_secrets_redacted_before_model(ctx) -> None:
    llm = ScriptedLLM([LLMResponse("ok")])
    Agent(llm, default_registry(load_plugins=False), ctx, "sys").run(
        [Message(role="user", content="my key is sk-ant-api03-SECRETSECRETSECRET")])
    assert "SECRETSECRET" not in llm.calls[0][0][0].content


def test_assistant_fast_path_skips_model(cfg) -> None:
    llm = ScriptedLLM([])
    a = Assistant(cfg, RecordingConfirmer(), llm=llm, memory=MemoryStore(),
                  tools=default_registry(load_plugins=False))
    reply = a.ask("¿qué hora es?")
    assert reply.fast and reply.text.startswith("Son las")
    assert llm.calls == []


def test_assistant_keeps_conversation(cfg) -> None:
    llm = ScriptedLLM([LLMResponse("Hola Onofre"), LLMResponse("Te llamas Onofre")])
    a = Assistant(cfg, RecordingConfirmer(), llm=llm, memory=MemoryStore(),
                  tools=default_registry(load_plugins=False))
    a.ask("me llamo Onofre")
    a.ask("¿cómo me llamo?")
    sent = llm.calls[1][0]
    assert [m.role for m in sent] == ["user", "assistant", "user"]
    assert a.memory.recent_turns(a.session)[0] == ("user", "me llamo Onofre")
