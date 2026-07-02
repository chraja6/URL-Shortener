from datetime import UTC, datetime
from pathlib import Path

import pytest

import app.storage as storage
import scripts.storage_preflight as storage_preflight
from app.config import Settings, load_settings
from app.entities import ShortURL
from app.storage import (
    AliasCollisionError,
    JSONFileStore,
    MySQLStore,
    StorageConfigurationError,
    clear_storage_cache,
    get_configured_store,
    json_path_from_config,
    load_storage_yaml,
    mysql_config_status,
)


class FakeMySQLStore:
    backend_name = "mysql"

    def __init__(self, config: dict):
        self.config = config


class FailingMySQLStore:
    def __init__(self, config: dict):
        raise RuntimeError("simulated mysql connection failure")


class FakeIntegrityError(Exception):
    pass


class FakeCursor:
    def __init__(self, state: dict):
        self.state = state
        self.result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def execute(self, statement: str, params: tuple = ()) -> None:
        self.state["statements"].append(statement)
        normalized = " ".join(statement.lower().split())
        if normalized.startswith("select * from short_urls"):
            self.result = self.state["urls"].get(params[0])
        elif normalized.startswith("insert into short_urls"):
            short_code = params[1]
            if short_code in self.state["urls"]:
                raise FakeIntegrityError
            self.state["urls"][short_code] = {
                "id": params[0],
                "short_code": params[1],
                "long_url": params[2],
                "title": params[3],
                "tags": params[4],
                "expires_at": params[5],
                "disabled_at": params[6],
                "deleted_at": params[7],
                "created_at": params[8],
                "updated_at": params[9],
            }
            self.result = None
        elif normalized.startswith("update short_urls"):
            row = self.state["urls"][params[7]]
            row.update(
                {
                    "long_url": params[0],
                    "title": params[1],
                    "tags": params[2],
                    "expires_at": params[3],
                    "disabled_at": params[4],
                    "deleted_at": params[5],
                    "updated_at": params[6],
                }
            )
            self.result = None
        elif normalized.startswith("insert into click_events"):
            event = {
                "id": len(self.state["clicks"]) + 1,
                "short_url_id": params[0],
                "clicked_at": datetime.now(UTC),
                "referrer": params[1],
                "user_agent_summary": params[2],
                "ip_hash": params[3],
            }
            self.state["clicks"].append(event)
            self.result = None
        elif normalized.startswith("select count(*)"):
            self.result = {
                "click_count": sum(
                    1 for event in self.state["clicks"] if event["short_url_id"] == params[0]
                )
            }
        elif normalized.startswith("select * from click_events"):
            self.result = [
                event for event in self.state["clicks"] if event["short_url_id"] == params[0]
            ][: params[1]]
        elif normalized.startswith("select 1"):
            self.result = {"ok": 1}
        else:
            self.result = None

    def fetchone(self):
        return self.result

    def fetchall(self):
        return self.result or []


class FakeConnection:
    def __init__(self, state: dict):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def cursor(self):
        return FakeCursor(self.state)

    def commit(self) -> None:
        return None


class FakePyMySQL:
    class cursors:
        DictCursor = object

    class err:
        IntegrityError = FakeIntegrityError

    def __init__(self):
        self.state = {"urls": {}, "clicks": [], "statements": []}

    def connect(self, **kwargs):
        self.last_connect_kwargs = kwargs
        return FakeConnection(self.state)


def write_yaml(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def test_mysql_configuration_present_and_valid_selects_mysql(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
storage:
  json:
    file: fallback.json
  mysql:
    enabled: true
    host: localhost
    port: 3306
    database: url_shortener
    user: app_user
    password: app_password
""",
    )
    monkeypatch.setattr(storage, "MySQLStore", FakeMySQLStore)
    clear_storage_cache()

    backend = get_configured_store(str(config_path), str(tmp_path / "fallback.json"))

    assert isinstance(backend, FakeMySQLStore)
    assert backend.config["database"] == "url_shortener"


def test_valid_mysql_config_falls_back_to_json_when_connection_fails(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
storage:
  json:
    file: __JSON_FILE__
  mysql:
    enabled: true
    host: wrong-host
    port: 3306
    database: url_shortener
    user: root123
    password: root
""".replace("__JSON_FILE__", str(tmp_path / "fallback.json").replace("\\", "\\\\")),
    )
    monkeypatch.setattr(storage, "MySQLStore", FailingMySQLStore)
    clear_storage_cache()

    backend = get_configured_store(str(config_path), str(tmp_path / "env-fallback.json"))

    assert isinstance(backend, JSONFileStore)
    assert backend.path == tmp_path / "fallback.json"


def test_force_json_storage_skips_mysql_even_when_config_is_valid(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
storage:
  json:
    file: __JSON_FILE__
  mysql:
    enabled: true
    host: localhost
    port: 3306
    database: url_shortener
    user: root123
    password: root
""".replace("__JSON_FILE__", str(tmp_path / "forced.json").replace("\\", "\\\\")),
    )
    monkeypatch.setattr(storage, "MySQLStore", FailingMySQLStore)
    clear_storage_cache()

    backend = get_configured_store(str(config_path), str(tmp_path / "env.json"), True)

    assert isinstance(backend, JSONFileStore)
    assert backend.path == tmp_path / "forced.json"


def test_force_json_storage_accepts_windows_batch_whitespace() -> None:
    settings = Settings(FORCE_JSON_STORAGE="true ")

    assert settings.force_json_storage is True


@pytest.mark.parametrize(
    "yaml_body",
    [
        """
storage:
  mysql:
    enabled: false
""",
        """
storage:
  mysql:
    enabled: true
    host: localhost
    database: url_shortener
    user: app_user
""",
    ],
)
def test_mysql_missing_incomplete_or_disabled_falls_back_to_json(tmp_path, yaml_body) -> None:
    config_path = write_yaml(tmp_path / "storage.yaml", yaml_body)
    clear_storage_cache()

    backend = get_configured_store(str(config_path), str(tmp_path / "fallback.json"))

    assert isinstance(backend, JSONFileStore)
    assert backend.backend_name == "json"


def test_missing_yaml_uses_json_fallback(tmp_path) -> None:
    clear_storage_cache()

    backend = get_configured_store(str(tmp_path / "missing.yaml"), str(tmp_path / "fallback.json"))

    assert isinstance(backend, JSONFileStore)
    assert backend.ping() is True


def test_json_store_reads_utf8_bom_file(tmp_path) -> None:
    data_file = tmp_path / "url_shortener.json"
    data_file.write_text(
        '{\n  "clicks": [],\n  "next_click_id": 1,\n  "urls": {}\n}\n',
        encoding="utf-8-sig",
    )

    store = JSONFileStore(str(data_file))

    assert store.ping() is True


def test_invalid_yaml_mapping_raises_configuration_error(tmp_path) -> None:
    config_path = write_yaml(tmp_path / "storage.yaml", "- not\n- a\n- mapping\n")

    with pytest.raises(StorageConfigurationError):
        load_storage_yaml(str(config_path))


def test_mysql_config_status_reports_missing_required_fields() -> None:
    ready, missing = mysql_config_status(
        {
            "storage": {
                "mysql": {
                    "enabled": True,
                    "host": "localhost",
                    "database": "url_shortener",
                }
            }
        }
    )

    assert ready is False
    assert missing == ["user", "password"]


def test_mysql_config_status_treats_placeholders_as_incomplete() -> None:
    ready, missing = mysql_config_status(
        {
            "storage": {
                "mysql": {
                    "enabled": True,
                    "host": "<host_name>",
                    "port": "<port>",
                    "database": "url_shortener",
                    "user": "<db_uname>",
                    "password": "<db_pwd>",
                }
            }
        }
    )

    assert ready is False
    assert missing == ["host", "user", "password", "port"]


def test_preflight_returns_prompt_code_for_placeholder_mysql_config(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
storage:
  mysql:
    enabled: true
    host: <host_name>
    port: <port>
    database: url_shortener
    user: <db_uname>
    password: <db_pwd>
""",
    )
    monkeypatch.setattr(storage_preflight.sys, "argv", ["storage_preflight.py", str(config_path)])

    assert storage_preflight.main() == 4


def test_json_path_from_yaml_overrides_environment_default(tmp_path) -> None:
    settings = Settings(DATA_FILE=str(tmp_path / "env.json"))
    config = {"storage": {"json": {"file": str(tmp_path / "yaml.json")}}}

    assert json_path_from_config(config, settings) == str(tmp_path / "yaml.json")


def test_storage_environment_overrides_yaml_values(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
storage:
  json:
    file: yaml.json
  mysql:
    enabled: false
    host: yaml-host
    port: 3306
    database: yaml_database
    user: yaml_user
    password: yaml_password
""",
    )
    monkeypatch.setenv("STORAGE_JSON_FILE", str(tmp_path / "env.json"))
    monkeypatch.setenv("STORAGE_MYSQL_ENABLED", "true")
    monkeypatch.setenv("STORAGE_MYSQL_HOST", "mysql")
    monkeypatch.setenv("STORAGE_MYSQL_PORT", "3307")
    monkeypatch.setenv("STORAGE_MYSQL_DATABASE", "env_database")
    monkeypatch.setenv("STORAGE_MYSQL_USER", "env_user")
    monkeypatch.setenv("STORAGE_MYSQL_PASSWORD", "env_password")
    monkeypatch.setenv("STORAGE_MYSQL_CONNECT_TIMEOUT", "12")

    config = load_storage_yaml(str(config_path))

    assert config["storage"]["json"]["file"] == str(tmp_path / "env.json")
    assert config["storage"]["mysql"] == {
        "enabled": True,
        "host": "mysql",
        "port": "3307",
        "database": "env_database",
        "user": "env_user",
        "password": "env_password",
        "connect_timeout": "12",
    }


def test_settings_loads_application_values_from_yaml(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
app:
  name: YAML URL Shortener
  env: prod
  base_url: https://short.example
server:
  host: 127.0.0.1
  port: 9000
security:
  api_keys:
    - yaml-key
  ip_hash_secret: yaml-secret
  cors_allowed_origins:
    - https://app.example
  max_request_bytes: 4096
validation:
  url_max_length: 1024
  alias_min_length: 4
  alias_max_length: 32
  code_length: 9
  code_retry_limit: 11
rate_limits:
  create_per_minute: 12
  analytics_per_minute: 13
  redirect_per_minute: 14
ui:
  default_long_url: https://example.org/default
storage:
  json:
    file: ./data/custom.json
  mysql:
    enabled: false
""",
    )
    monkeypatch.setenv("APP_CONFIG_PATH", str(config_path))

    settings = load_settings()

    assert settings.app_name == "YAML URL Shortener"
    assert settings.app_env == "prod"
    assert settings.base_url == "https://short.example"
    assert settings.app_host == "127.0.0.1"
    assert settings.app_port == 9000
    assert settings.data_file == "./data/custom.json"
    assert settings.api_key_set == {"yaml-key"}
    assert settings.ip_hash_secret == "yaml-secret"  # noqa: S105
    assert settings.cors_origins == ["https://app.example"]
    assert settings.max_request_bytes == 4096
    assert settings.url_max_length == 1024
    assert settings.alias_min_length == 4
    assert settings.alias_max_length == 32
    assert settings.code_length == 9
    assert settings.code_retry_limit == 11
    assert settings.rate_limit_create_per_minute == 12
    assert settings.rate_limit_analytics_per_minute == 13
    assert settings.rate_limit_redirect_per_minute == 14
    assert settings.ui_default_long_url == "https://example.org/default"


def test_environment_overrides_yaml_settings(tmp_path, monkeypatch) -> None:
    config_path = write_yaml(
        tmp_path / "storage.yaml",
        """
app:
  base_url: https://yaml.example
security:
  api_keys:
    - yaml-key
  ip_hash_secret: yaml-secret
storage:
  json:
    file: ./data/yaml.json
  mysql:
    enabled: false
""",
    )
    monkeypatch.setenv("APP_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("BASE_URL", "https://env.example")
    monkeypatch.setenv("API_KEYS", "env-key")
    monkeypatch.setenv("IP_HASH_SECRET", "env-secret")

    settings = load_settings()

    assert settings.base_url == "https://env.example"
    assert settings.api_key_set == {"env-key"}
    assert settings.ip_hash_secret == "env-secret"  # noqa: S105


def test_prod_settings_reject_local_default_secrets() -> None:
    with pytest.raises(ValueError, match="API_KEYS"):
        Settings(APP_ENV="prod", API_KEYS="dev-local-key", IP_HASH_SECRET="prod-secret")

    with pytest.raises(ValueError, match="IP_HASH_SECRET"):
        Settings(APP_ENV="prod", API_KEYS="prod-key", IP_HASH_SECRET="dev-change-me")


def test_mysql_store_persists_urls_and_clicks_with_driver_adapter(monkeypatch) -> None:
    fake_driver = FakePyMySQL()
    monkeypatch.setattr(MySQLStore, "_load_driver", lambda self: fake_driver)
    monkeypatch.setattr(MySQLStore, "_ensure_schema", lambda self: None)
    store = MySQLStore(
        {
            "host": "localhost",
            "port": 3306,
            "database": "url_shortener",
            "user": "app_user",
            "password": "app_password",
        }
    )
    entity = ShortURL(short_code="demo", long_url="https://example.com")

    assert any(
        "CREATE DATABASE IF NOT EXISTS `url_shortener`" in statement
        for statement in fake_driver.state["statements"]
    )

    created = store.create_url(entity)
    loaded = store.get_url_by_code("demo")
    assert created.short_code == "demo"
    assert loaded is not None
    assert loaded.long_url == "https://example.com"

    loaded.title = "Updated"
    store.save_url(loaded)
    assert store.get_url_by_code("demo").title == "Updated"

    store.record_click_event(
        short_url_id=loaded.id,
        referrer="https://referrer.example",
        user_agent_summary="pytest",
        ip_hash="hash",
    )
    assert store.count_clicks(loaded.id) == 1
    assert store.recent_click_events(loaded.id)[0].referrer == "https://referrer.example"
    assert store.ping() is True

    with pytest.raises(AliasCollisionError):
        store.create_url(entity)


def test_mysql_store_rejects_unsafe_database_name(monkeypatch) -> None:
    fake_driver = FakePyMySQL()
    monkeypatch.setattr(MySQLStore, "_load_driver", lambda self: fake_driver)

    with pytest.raises(StorageConfigurationError):
        MySQLStore(
            {
                "host": "localhost",
                "port": 3306,
                "database": "url-shortener;DROP",
                "user": "app_user",
                "password": "app_password",
            }
        )
