import pytest

from app.config import Settings
from app.database.seed import initialize_database


@pytest.fixture
def settings(tmp_path):
    config = Settings(database_path=tmp_path / "store.db", model="test-model")
    initialize_database(config.database_path)
    return config


@pytest.fixture
def db_path(settings):
    return settings.database_path
