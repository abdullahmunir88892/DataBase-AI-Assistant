"""Load only explicitly selected Gemini credentials; never fall back to another model."""
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseModel):
    api_key: SecretStr = SecretStr("")
    model: str = ""
    database_path: Path = ROOT / "store.db"
    max_tool_rounds: int = Field(default=5, ge=1, le=10)
    query_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    model_timeout_seconds: int = 30

    @property
    def configured(self) -> bool:
        return bool(self.api_key.get_secret_value().strip() and self.model.strip())


def get_settings() -> Settings:
    load_dotenv(ROOT / ".env", override=False, encoding="utf-8-sig")
    return Settings(
        api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", ""),
        model=os.getenv("GEMINI_MODEL", "").strip(),
    )
