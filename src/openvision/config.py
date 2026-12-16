"""Configuration: a single TOML file plus ``OPENVISION_*`` environment overrides.

Lookup order (later wins):
1. built-in defaults
2. ``~/.openvision/config.toml`` (or the path in ``OPENVISION_CONFIG``)
3. environment variables such as ``OPENVISION_LLM__PROVIDERS`` (double underscore = nesting)
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

HOME = Path(os.environ.get("OPENVISION_HOME", Path.home() / ".openvision"))


class ProviderConfig(BaseModel):
    """One LLM backend. ``kind`` selects the adapter."""

    kind: Literal["anthropic", "ollama", "openai", "claude-code"]
    model: str
    base_url: str | None = None
    api_key_env: str | None = None
    vision: bool = False
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    timeout: float = 120.0


class LLMConfig(BaseModel):
    # Order matters: the router tries providers in this order and falls back on errors.
    providers: list[ProviderConfig] = Field(
        default_factory=lambda: [
            ProviderConfig(kind="ollama", model="qwen3:8b", base_url="http://127.0.0.1:11434"),
            ProviderConfig(
                kind="anthropic",
                model="claude-opus-5-5",
                api_key_env="ANTHROPIC_API_KEY",
                vision=True,
                effort="medium",
            ),
        ]
    )
    vision_providers: list[ProviderConfig] = Field(
        default_factory=lambda: [
            ProviderConfig(kind="ollama", model="qwen2.5vl:7b", vision=True,
                           base_url="http://127.0.0.1:11434"),
        ]
    )
    max_tool_steps: int = 12
    privacy_mode: Literal["local_first", "local_only", "cloud_first"] = "local_first"


class VoiceConfig(BaseModel):
    enabled: bool = True
    wake_words: list[str] = Field(default_factory=lambda: ["vision", "visión", "hey vision"])
    require_wake_word: bool = True
    speaker_lock: bool = True
    encoder: Literal["auto", "ecapa", "mfcc"] = "auto"
    min_enroll_samples: int = 5
    threshold_override: float | None = None
    adaptive_update: bool = True
    stt_model: str = "small"
    language: str | None = None  # None = auto-detect
    sample_rate: int = 16000
    tts_enabled: bool = True
    tts_rate: int = 185


class SafetyConfig(BaseModel):
    confirm_installs: bool = True
    confirm_code_execution: bool = True
    allow_shell: bool = False
    shell_denylist: list[str] = Field(
        default_factory=lambda: [
            "rm -rf /", "mkfs", "dd if=", ":(){", "format c:", "shutdown", "reboot",
            "del /s", "reg delete", "chmod -R 777 /",
        ]
    )
    redact_secrets: bool = True
    run_timeout_seconds: int = 60


class ProactiveConfig(BaseModel):
    enabled: bool = True
    interval_minutes: int = 30
    quiet_hours: tuple[int, int] = (23, 7)
    use_llm: bool = True


class AppConfig(BaseModel):
    user_name: str = "friend"
    assistant_name: str = "Vision"
    language: str = "es"
    workspace: Path = Field(default_factory=lambda: Path.home() / "VisionWorkspace")
    data_dir: Path = HOME
    llm: LLMConfig = Field(default_factory=LLMConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    proactive: ProactiveConfig = Field(default_factory=ProactiveConfig)

    @property
    def profiles_dir(self) -> Path:
        return self.data_dir / "voiceprints"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "memory.sqlite3"

    @property
    def audit_path(self) -> Path:
        return self.data_dir / "audit.jsonl"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _env_overrides(environ: dict[str, str]) -> dict[str, Any]:
    """Turn ``OPENVISION_VOICE__SPEAKER_LOCK=false`` into a nested override dict."""
    result: dict[str, Any] = {}
    for key, value in environ.items():
        if not key.startswith("OPENVISION_") or key in {"OPENVISION_CONFIG", "OPENVISION_HOME"}:
            continue
        path = key.removeprefix("OPENVISION_").lower().split("__")
        node = result
        for part in path[:-1]:
            node = node.setdefault(part, {})
        node[path[-1]] = value
    return result


def default_config_path() -> Path:
    return Path(os.environ.get("OPENVISION_CONFIG", HOME / "config.toml"))


def load_config(path: Path | None = None, environ: dict[str, str] | None = None) -> AppConfig:
    path = path or default_config_path()
    data: dict[str, Any] = {}
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    data = _deep_merge(data, _env_overrides(dict(os.environ if environ is None else environ)))
    return AppConfig.model_validate(data)
