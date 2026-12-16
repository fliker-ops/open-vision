from pathlib import Path

from openvision.config import load_config


def test_defaults_include_claude_and_ollama(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "missing.toml", environ={})
    kinds = {p.kind for p in cfg.llm.providers}
    assert {"anthropic", "ollama"} <= kinds
    claude = next(p for p in cfg.llm.providers if p.kind == "anthropic")
    assert claude.model == "claude-opus-5-5"
    assert cfg.safety.confirm_installs and not cfg.safety.allow_shell


def test_toml_and_env_override(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text('language = "en"\n[voice]\nspeaker_lock = true\n', encoding="utf-8")
    cfg = load_config(path, environ={"OPENVISION_VOICE__SPEAKER_LOCK": "false",
                                     "OPENVISION_LLM__PRIVACY_MODE": "local_only"})
    assert cfg.language == "en"
    assert cfg.voice.speaker_lock is False
    assert cfg.llm.privacy_mode == "local_only"


def test_example_config_parses() -> None:
    import tomllib

    from openvision.config import AppConfig

    example = Path(__file__).parents[1] / "src/openvision/config.example.toml"
    cfg = AppConfig.model_validate(tomllib.loads(example.read_text(encoding="utf-8")))
    assert cfg.voice.min_enroll_samples == 6
