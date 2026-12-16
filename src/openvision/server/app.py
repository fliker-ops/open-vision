"""Local HTTP API (127.0.0.1 only) so other apps, scripts or a phone shortcut can talk to
Vision. Remote actions that need permission are denied unless a terminal is attached."""

from __future__ import annotations

import secrets
from typing import Any

from openvision.assistant import Assistant
from openvision.config import AppConfig
from openvision.proactive.engine import ProactiveEngine
from openvision.safety.permissions import AutoDeny, Confirmer


def create_app(cfg: AppConfig, confirmer: Confirmer | None = None,
               token: str | None = None) -> Any:
    from fastapi import Depends, FastAPI, Header, HTTPException
    from pydantic import BaseModel

    token = token or secrets.token_urlsafe(24)
    assistant = Assistant(cfg, confirmer or AutoDeny())
    engine = ProactiveEngine(cfg, assistant.memory, assistant.llm)
    app = FastAPI(title="Open Vision", version="0.1.0")
    app.state.token = token

    def auth(authorization: str = Header(default="")) -> None:
        if not secrets.compare_digest(authorization, f"Bearer {token}"):
            raise HTTPException(status_code=401, detail="invalid token")

    class AskIn(BaseModel):
        text: str

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/ask", dependencies=[Depends(auth)])
    def ask(body: AskIn) -> dict[str, Any]:
        reply = assistant.ask(body.text)
        tools = [t.name for t in reply.result.traces] if reply.result else []
        return {"reply": reply.text, "tools": tools}

    @app.get("/suggestions", dependencies=[Depends(auth)])
    def suggestions() -> list[dict[str, Any]]:
        return [s.__dict__ for s in engine.suggest()]

    return app
