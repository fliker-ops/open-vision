"""Risk-tiered permission gate. Every side effect passes through here."""

from __future__ import annotations

import enum
from collections.abc import Callable
from typing import Protocol

from openvision.safety.audit import AuditLog


class Risk(enum.IntEnum):
    SAFE = 0  # read-only or fully reversible inside the workspace
    CONFIRM = 1  # installs, running generated code, opening apps
    DANGEROUS = 2  # arbitrary shell; needs an explicit typed confirmation every time


class Confirmer(Protocol):
    def confirm(self, title: str, detail: str, risk: Risk) -> bool: ...


class AutoApprove:
    """For tests and fully trusted automation."""

    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        return True


class AutoDeny:
    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        return False


class PermissionManager:
    def __init__(self, confirmer: Confirmer, audit: AuditLog | None = None,
                 on_prompt: Callable[[str], None] | None = None) -> None:
        self.confirmer = confirmer
        self.audit = audit
        self.on_prompt = on_prompt
        self._session_grants: set[str] = set()

    def grant_for_session(self, key: str) -> None:
        self._session_grants.add(key)

    def request(self, action: str, detail: str, risk: Risk, grant_key: str | None = None) -> bool:
        granted = risk == Risk.CONFIRM and grant_key is not None \
            and grant_key in self._session_grants
        if risk == Risk.SAFE or granted:
            allowed = True
        else:
            if self.on_prompt:
                self.on_prompt(action)
            allowed = bool(self.confirmer.confirm(action, detail, risk))
        if self.audit:
            self.audit.record("permission", action=action, detail=detail[:500],
                              risk=risk.name, allowed=allowed)
        return allowed
