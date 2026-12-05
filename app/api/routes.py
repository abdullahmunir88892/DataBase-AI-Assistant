import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from app.agent.errors import AssistantError
from app.agent.graph import DatabaseAssistant
from app.api.schemas import AskRequest, AskResponse
from app.database.db import inspect_schema

router = APIRouter()


def get_assistant(request: Request):
    # Stateless per request: histories belong to the requesting browser, not a global session.
    return DatabaseAssistant(request.app.state.settings)


@router.get("/health")
def health(request: Request):
    settings = request.app.state.settings
    try:
        schema = inspect_schema(settings.database_path)
        ready = all(table["columns"] for table in schema["tables"])
    except sqlite3.Error:
        ready = False
    return {"status": "ok" if ready else "degraded", "database_ready": ready,
            "gemini_configured": settings.configured, "model": settings.model or None,
            "gemini_connectivity": "not_checked"}


@router.get("/database/schema")
def database_schema(request: Request):
    try:
        return inspect_schema(request.app.state.settings.database_path)
    except sqlite3.Error:
        raise HTTPException(503, detail="Database unavailable. Run the initialization script.") from None


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, assistant=Depends(get_assistant)):
    try:
        return assistant.ask(payload)
    except AssistantError:
        raise
    except Exception:
        raise HTTPException(500, detail="The assistant could not complete the request. Please retry.") from None
