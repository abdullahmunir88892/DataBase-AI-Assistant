from app.config import get_settings


def test_google_key_alias_and_primary_precedence(monkeypatch):
    monkeypatch.setattr("app.config.load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-alias-key")
    monkeypatch.setenv("GEMINI_MODEL", "chosen-model")
    settings = get_settings()
    assert settings.api_key.get_secret_value() == "fake-alias-key"
    assert settings.model == "chosen-model"
    assert "fake-alias-key" not in repr(settings)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-primary-key")
    assert get_settings().api_key.get_secret_value() == "fake-primary-key"
