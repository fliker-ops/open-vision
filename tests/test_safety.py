import json

from openvision.safety.audit import AuditLog
from openvision.safety.permissions import PermissionManager, Risk
from openvision.safety.redaction import redact
from tests.conftest import RecordingConfirmer


def test_safe_actions_never_prompt() -> None:
    c = RecordingConfirmer(False)
    assert PermissionManager(c).request("read", "x", Risk.SAFE)
    assert c.asked == []


def test_confirm_and_session_grant() -> None:
    c = RecordingConfirmer(False)
    pm = PermissionManager(c)
    assert not pm.request("run", "python x.py", Risk.CONFIRM, grant_key="run:x")
    pm.grant_for_session("run:x")
    assert pm.request("run", "python x.py", Risk.CONFIRM, grant_key="run:x")
    # dangerous actions are never covered by a session grant
    pm.grant_for_session("shell")
    assert not pm.request("shell", "ls", Risk.DANGEROUS, grant_key="shell")


def test_audit_log_is_redacted(tmp_path) -> None:
    log = AuditLog(tmp_path / "audit.jsonl")
    pm = PermissionManager(RecordingConfirmer(True), log)
    pm.request("install", "token=ghp_" + "a" * 36, Risk.CONFIRM)
    entry = log.tail(1)[0]
    assert entry["allowed"] is True
    assert "ghp_" not in json.dumps(entry)


def test_redaction_patterns() -> None:
    text = ("key sk-ant-api03-abcdefghijklmnop and AKIAABCDEFGHIJKLMNOP "
            "password: hunter2 card 4111 1111 1111 1111")
    out = redact(text)
    for secret in ("sk-ant-api03", "AKIAABCDEFGHIJKLMNOP", "hunter2", "4111 1111"):
        assert secret not in out
