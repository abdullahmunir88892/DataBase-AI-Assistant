"""Explicit live check: selected model metadata + real tool calls + actual SQL result."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google import genai
from google.genai import types

from app.agent.errors import AssistantError, provider_error
from app.agent.graph import DatabaseAssistant
from app.api.schemas import AskRequest
from app.config import get_settings
from app.database.seed import initialize_database


def verify():
    settings = get_settings()
    if not settings.configured:
        raise AssistantError("gemini_not_configured", "Set GEMINI_MODEL and GEMINI_API_KEY (or GOOGLE_API_KEY) in .env.")
    print(f"Configured model: {settings.model}")
    try:
        with genai.Client(api_key=settings.api_key.get_secret_value(), vertexai=False,
                          http_options=types.HttpOptions(timeout=30000)) as client:
            metadata = client.models.get(model=settings.model)
            print(f"Model accessible: {metadata.name}")
            actions = getattr(metadata, "supported_actions", None)
            if actions and "generateContent" not in actions:
                raise AssistantError("gemini_model_unavailable", "Configured GEMINI_MODEL does not advertise generateContent support.")
    except AssistantError:
        raise
    except Exception as error:
        raise provider_error(error) from None
    initialize_database(settings.database_path)
    response = DatabaseAssistant(settings).ask(AskRequest(question="How many customers are in the database?"))
    if not response.results or response.results[-1].rows != [[8]]:
        raise AssistantError("verification_failed", "Gemini did not return the expected customer count of 8. Inspect the query manually.")
    print(json.dumps(response.model_dump(), indent=2, ensure_ascii=True))
    print("PASS: real Gemini tool calling returned the correct count from SQLite.")


if __name__ == "__main__":
    try:
        verify()
    except AssistantError as error:
        print(f"FAIL [{error.code}]: {error}")
        sys.exit(1)
