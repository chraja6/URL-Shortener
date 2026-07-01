import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.storage import clear_storage_cache


@pytest.fixture
def settings(tmp_path) -> Settings:
    storage_config = tmp_path / "storage.yaml"
    storage_config.write_text(
        """
storage:
  json:
    enabled: true
    file: __DATA_FILE__
  mysql:
    enabled: false
""".replace("__DATA_FILE__", str(tmp_path / "url_shortener.json").replace("\\", "\\\\")),
        encoding="utf-8",
    )
    return Settings(
        BASE_URL="http://testserver",
        STORAGE_CONFIG_PATH=str(storage_config),
        DATA_FILE=str(tmp_path / "url_shortener.json"),
        API_KEYS="test-key",
        IP_HASH_SECRET="test-secret",
        RATE_LIMIT_CREATE_PER_MINUTE=1000,
        RATE_LIMIT_ANALYTICS_PER_MINUTE=1000,
        RATE_LIMIT_REDIRECT_PER_MINUTE=1000,
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    clear_storage_cache()
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def api_key_headers() -> dict[str, str]:
    return {"X-API-Key": "test-key"}
