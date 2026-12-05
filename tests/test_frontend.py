from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

from app.database.db import inspect_schema

FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "streamlit_app.py"


def test_dashboard_question_and_results(settings, monkeypatch):
    monkeypatch.setenv("APP_MODE", "api")
    def get(url, **kwargs):
        payload = {"database_ready": True, "model": "mock", "gemini_configured": True} if url.endswith("/health") else inspect_schema(settings.database_path)
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))
    result = {"answer": "There are 8 customers.", "model": "mock", "sql": "SELECT COUNT(*) FROM Customers",
              "results": [{"sql": "SELECT COUNT(*) FROM Customers", "columns": ["count"], "rows": [[8]],
                           "row_count": 1, "truncated": False}],
              "tool_executions": [{"name": "execute_sql", "status": "success", "detail": "Returned 1 rows", "duration_ms": 1}]}
    with patch("httpx.get", side_effect=get), patch("httpx.post", return_value=httpx.Response(200, json=result)) as post:
        ui = AppTest.from_file(str(FRONTEND), default_timeout=20).run()
        assert not ui.exception
        assert ui.title[0].value == "Database AI Assistant"
        ui.text_area(key="question").set_value("How many customers?")
        next(button for button in ui.button if button.label == "Ask assistant →").click().run()
        assert not ui.exception
        assert ui.dataframe[0].value.iloc[0, 0] == 8
        assert post.call_args.kwargs["json"]["history"] == []
        ui.text_area(key="question").set_value("Which city?")
        next(button for button in ui.button if button.label == "Ask assistant →").click().run()
        assert len(post.call_args.kwargs["json"]["history"]) == 2


def test_dashboard_backend_unavailable(monkeypatch):
    monkeypatch.setenv("APP_MODE", "api")
    with patch("httpx.get", side_effect=httpx.ConnectError("offline")):
        ui = AppTest.from_file(str(FRONTEND), default_timeout=20).run()
        assert not ui.exception
        assert any("Backend unavailable" in warning.value for warning in ui.warning)
        assert next(button for button in ui.button if button.label == "Ask assistant →").disabled


def test_embedded_mode_uses_same_agent(settings, monkeypatch):
    from app.api.schemas import AskResponse
    monkeypatch.setenv("APP_MODE", "embedded")
    with patch("app.config.get_settings", return_value=settings), patch("app.agent.graph.DatabaseAssistant") as assistant:
        assistant.return_value.ask.return_value = AskResponse(answer="There are 8 customers.", model="mock")
        ui = AppTest.from_file(str(FRONTEND), default_timeout=20).run()
        assert not ui.exception
        ui.text_area(key="question").set_value("Count customers")
        next(button for button in ui.button if button.label == "Ask assistant →").click().run()
        assert not ui.exception
        assert assistant.return_value.ask.call_args.args[0].question == "Count customers"
