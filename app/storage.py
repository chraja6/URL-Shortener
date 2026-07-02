import json
import logging
import os
import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

import yaml
from fastapi import Depends

from app.config import Settings, get_settings
from app.entities import ClickEvent, ShortURL

logger = logging.getLogger(__name__)
MYSQL_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")
PLACEHOLDER_PATTERN = re.compile(r"^<.+>$")


class AliasCollisionError(Exception):
    pass


class StorageConfigurationError(Exception):
    pass


class StorageBackend(Protocol):
    backend_name: str

    def get_url_by_code(self, short_code: str) -> ShortURL | None:
        pass

    def create_url(self, entity: ShortURL) -> ShortURL:
        pass

    def save_url(self, entity: ShortURL) -> ShortURL:
        pass

    def delete_url(self, short_code: str) -> bool:
        pass

    def record_click_event(
        self,
        *,
        short_url_id: str,
        referrer: str | None,
        user_agent_summary: str | None,
        ip_hash: str | None,
    ) -> None:
        pass

    def count_clicks(self, short_url_id: str) -> int:
        pass

    def recent_click_events(self, short_url_id: str, limit: int = 1000) -> list[ClickEvent]:
        pass

    def ping(self) -> bool:
        pass


def _empty_store() -> dict[str, Any]:
    return {"urls": {}, "clicks": [], "next_click_id": 1}


class JSONFileStore:
    backend_name = "json"

    def __init__(self, path: str):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write_unlocked(_empty_store())

    def _read_unlocked(self) -> dict[str, Any]:
        try:
            with self.path.open("r", encoding="utf-8-sig") as handle:
                data = json.load(handle)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"JSON data file is corrupted: {self.path}") from exc
        data.setdefault("urls", {})
        data.setdefault("clicks", [])
        data.setdefault("next_click_id", 1)
        return data

    def _write_unlocked(self, data: dict[str, Any]) -> None:
        temp_path = self.path.with_suffix(f"{self.path.suffix}.tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_path, self.path)

    def read(self) -> dict[str, Any]:
        with self._lock:
            return self._read_unlocked()

    def transaction(self, action):
        with self._lock:
            data = self._read_unlocked()
            result = action(data)
            self._write_unlocked(data)
            return result

    def get_url_by_code(self, short_code: str) -> ShortURL | None:
        raw = self.read()["urls"].get(short_code)
        return ShortURL.from_dict(raw) if raw else None

    def create_url(self, entity: ShortURL) -> ShortURL:
        def action(data: dict[str, Any]) -> ShortURL:
            if entity.short_code in data["urls"]:
                raise AliasCollisionError
            data["urls"][entity.short_code] = entity.to_dict()
            return entity

        return self.transaction(action)

    def save_url(self, entity: ShortURL) -> ShortURL:
        def action(data: dict[str, Any]) -> ShortURL:
            data["urls"][entity.short_code] = entity.to_dict()
            return entity

        return self.transaction(action)

    def delete_url(self, short_code: str) -> bool:
        def action(data: dict[str, Any]) -> bool:
            entity = data["urls"].pop(short_code, None)
            if entity is None:
                return False
            short_url_id = entity.get("id")
            data["clicks"] = [
                event
                for event in data["clicks"]
                if event.get("short_url_id") != short_url_id
            ]
            return True

        return self.transaction(action)

    def record_click_event(
        self,
        *,
        short_url_id: str,
        referrer: str | None,
        user_agent_summary: str | None,
        ip_hash: str | None,
    ) -> None:
        def action(data: dict[str, Any]) -> None:
            event = ClickEvent(
                id=int(data.get("next_click_id", 1)),
                short_url_id=short_url_id,
                referrer=referrer,
                user_agent_summary=user_agent_summary,
                ip_hash=ip_hash,
            )
            data["next_click_id"] = event.id + 1
            data["clicks"].append(event.to_dict())

        self.transaction(action)

    def count_clicks(self, short_url_id: str) -> int:
        return sum(1 for event in self.read()["clicks"] if event["short_url_id"] == short_url_id)

    def recent_click_events(self, short_url_id: str, limit: int = 1000) -> list[ClickEvent]:
        events = [
            ClickEvent.from_dict(event)
            for event in self.read()["clicks"]
            if event["short_url_id"] == short_url_id
        ]
        events.sort(key=lambda event: event.clicked_at, reverse=True)
        return events[:limit]

    def ping(self) -> bool:
        return isinstance(self.read(), dict)


class MySQLStore:
    backend_name = "mysql"

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self._pymysql = self._load_driver()
        self._ensure_database()
        self._ensure_schema()

    @staticmethod
    def _load_driver():
        try:
            import pymysql
        except ImportError as exc:
            raise StorageConfigurationError(
                "MySQL storage requires PyMySQL. Install requirements.txt first."
            ) from exc
        return pymysql

    def _database_name(self) -> str:
        database = str(self.config["database"])
        if not MYSQL_IDENTIFIER_PATTERN.fullmatch(database):
            raise StorageConfigurationError(
                "MySQL database name may only contain letters, numbers, and underscore"
            )
        return database

    def _connect(self, include_database: bool = True):
        kwargs = {
            "host": self.config["host"],
            "port": int(self.config.get("port", 3306)),
            "user": self.config["user"],
            "password": self.config["password"],
            "charset": "utf8mb4",
            "autocommit": False,
            "cursorclass": self._pymysql.cursors.DictCursor,
            "connect_timeout": int(self.config.get("connect_timeout", 5)),
        }
        if include_database:
            kwargs["database"] = self._database_name()
        return self._pymysql.connect(**kwargs)

    def _ensure_database(self) -> None:
        database = self._database_name()
        with self._connect(include_database=False) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            connection.commit()

    def _ensure_schema(self) -> None:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS short_urls (
                id VARCHAR(36) PRIMARY KEY,
                short_code VARCHAR(64) NOT NULL UNIQUE,
                long_url TEXT NOT NULL,
                title VARCHAR(200) NULL,
                tags JSON NOT NULL,
                expires_at DATETIME(6) NULL,
                disabled_at DATETIME(6) NULL,
                deleted_at DATETIME(6) NULL,
                created_at DATETIME(6) NOT NULL,
                updated_at DATETIME(6) NOT NULL,
                INDEX ix_short_urls_short_code (short_code),
                INDEX ix_short_urls_expiration (expires_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            """
            CREATE TABLE IF NOT EXISTS click_events (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                short_url_id VARCHAR(36) NOT NULL,
                clicked_at DATETIME(6) NOT NULL,
                referrer VARCHAR(512) NULL,
                user_agent_summary VARCHAR(256) NULL,
                ip_hash VARCHAR(64) NULL,
                INDEX ix_click_events_short_url_time (short_url_id, clicked_at),
                INDEX ix_click_events_time (clicked_at),
                CONSTRAINT fk_click_events_short_url
                    FOREIGN KEY (short_url_id) REFERENCES short_urls(id)
                    ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
        ]
        with self._connect() as connection:
            with connection.cursor() as cursor:
                for statement in statements:
                    cursor.execute(statement)
            connection.commit()

    @staticmethod
    def _row_to_url(row: dict[str, Any] | None) -> ShortURL | None:
        if row is None:
            return None
        tags = row.get("tags") or "[]"
        if isinstance(tags, str):
            tags = json.loads(tags)
        return ShortURL(
            id=row["id"],
            short_code=row["short_code"],
            long_url=row["long_url"],
            title=row.get("title"),
            tags=tags,
            expires_at=row.get("expires_at"),
            disabled_at=row.get("disabled_at"),
            deleted_at=row.get("deleted_at"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _row_to_click(row: dict[str, Any]) -> ClickEvent:
        return ClickEvent(
            id=int(row["id"]),
            short_url_id=row["short_url_id"],
            clicked_at=row["clicked_at"],
            referrer=row.get("referrer"),
            user_agent_summary=row.get("user_agent_summary"),
            ip_hash=row.get("ip_hash"),
        )

    def get_url_by_code(self, short_code: str) -> ShortURL | None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM short_urls WHERE short_code = %s", (short_code,))
                return self._row_to_url(cursor.fetchone())

    def create_url(self, entity: ShortURL) -> ShortURL:
        try:
            with self._connect() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO short_urls (
                            id, short_code, long_url, title, tags, expires_at,
                            disabled_at, deleted_at, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, %s, CAST(%s AS JSON), %s, %s, %s, %s, %s)
                        """,
                        (
                            entity.id,
                            entity.short_code,
                            entity.long_url,
                            entity.title,
                            json.dumps(entity.tags),
                            entity.expires_at,
                            entity.disabled_at,
                            entity.deleted_at,
                            entity.created_at,
                            entity.updated_at,
                        ),
                    )
                connection.commit()
        except self._pymysql.err.IntegrityError as exc:
            raise AliasCollisionError from exc
        return entity

    def save_url(self, entity: ShortURL) -> ShortURL:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE short_urls
                    SET long_url = %s,
                        title = %s,
                        tags = CAST(%s AS JSON),
                        expires_at = %s,
                        disabled_at = %s,
                        deleted_at = %s,
                        updated_at = %s
                    WHERE short_code = %s
                    """,
                    (
                        entity.long_url,
                        entity.title,
                        json.dumps(entity.tags),
                        entity.expires_at,
                        entity.disabled_at,
                        entity.deleted_at,
                        entity.updated_at,
                        entity.short_code,
                    ),
                )
            connection.commit()
        return entity

    def delete_url(self, short_code: str) -> bool:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM short_urls WHERE short_code = %s", (short_code,))
                deleted = cursor.rowcount > 0
            connection.commit()
        return deleted

    def record_click_event(
        self,
        *,
        short_url_id: str,
        referrer: str | None,
        user_agent_summary: str | None,
        ip_hash: str | None,
    ) -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO click_events (
                        short_url_id, clicked_at, referrer, user_agent_summary, ip_hash
                    )
                    VALUES (%s, UTC_TIMESTAMP(6), %s, %s, %s)
                    """,
                    (short_url_id, referrer, user_agent_summary, ip_hash),
                )
            connection.commit()

    def count_clicks(self, short_url_id: str) -> int:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) AS click_count FROM click_events WHERE short_url_id = %s",
                    (short_url_id,),
                )
                return int(cursor.fetchone()["click_count"])

    def recent_click_events(self, short_url_id: str, limit: int = 1000) -> list[ClickEvent]:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT * FROM click_events
                    WHERE short_url_id = %s
                    ORDER BY clicked_at DESC
                    LIMIT %s
                    """,
                    (short_url_id, int(limit)),
                )
                return [self._row_to_click(row) for row in cursor.fetchall()]

    def ping(self) -> bool:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1 AS ok")
                row = cursor.fetchone()
        return bool(row and row["ok"] == 1)


def load_storage_yaml(path: str) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        logger.info("Storage YAML not found; using JSON storage", extra={"path": str(config_path)})
        return apply_storage_env_overrides({})
    with config_path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    if not isinstance(loaded, dict):
        raise StorageConfigurationError("Storage YAML must contain a mapping")
    return apply_storage_env_overrides(loaded)


def _env_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def apply_storage_env_overrides(config: dict[str, Any]) -> dict[str, Any]:
    storage_config = dict(config.get("storage") or {})
    json_config = dict(storage_config.get("json") or {})
    mysql_config = dict(storage_config.get("mysql") or {})

    if json_file := os.getenv("STORAGE_JSON_FILE"):
        json_config["file"] = json_file

    mysql_overrides = {
        "STORAGE_MYSQL_HOST": "host",
        "STORAGE_MYSQL_PORT": "port",
        "STORAGE_MYSQL_DATABASE": "database",
        "STORAGE_MYSQL_USER": "user",
        "STORAGE_MYSQL_PASSWORD": "password",
        "STORAGE_MYSQL_CONNECT_TIMEOUT": "connect_timeout",
    }
    for env_name, config_key in mysql_overrides.items():
        if value := os.getenv(env_name):
            mysql_config[config_key] = value

    if enabled := os.getenv("STORAGE_MYSQL_ENABLED"):
        mysql_config["enabled"] = _env_bool(enabled)

    if json_config:
        storage_config["json"] = json_config
    if mysql_config:
        storage_config["mysql"] = mysql_config
    if storage_config:
        return {**config, "storage": storage_config}
    return config


def mysql_config_status(config: dict[str, Any]) -> tuple[bool, list[str]]:
    mysql_config = (config.get("storage") or {}).get("mysql") or {}
    if not mysql_config.get("enabled", False):
        return False, []
    required = ["host", "database", "user", "password"]
    invalid = [
        field
        for field in required
        if not mysql_config.get(field)
        or PLACEHOLDER_PATTERN.fullmatch(str(mysql_config.get(field)))
    ]
    port = mysql_config.get("port", 3306)
    try:
        int(port)
    except (TypeError, ValueError):
        invalid.append("port")
    return not invalid, invalid


def json_path_from_config(config: dict[str, Any], settings: Settings) -> str:
    json_config = (config.get("storage") or {}).get("json") or {}
    return str(json_config.get("file") or settings.data_file)


def build_storage_backend(settings: Settings) -> StorageBackend:
    config = load_storage_yaml(settings.storage_config_path)
    json_path = json_path_from_config(config, settings)
    if settings.force_json_storage:
        logger.warning(
            "FORCE_JSON_STORAGE is enabled; using JSON storage",
            extra={"fallback_file": json_path},
        )
        return JSONFileStore(json_path)
    mysql_ready, missing = mysql_config_status(config)
    mysql_config = (config.get("storage") or {}).get("mysql") or {}
    if mysql_config.get("enabled") and not mysql_ready:
        logger.info(
            "MySQL storage configuration is incomplete; falling back to JSON",
            extra={"missing_fields": missing},
        )
    if mysql_ready:
        try:
            return MySQLStore(mysql_config)
        except Exception as exc:
            logger.warning(
                "MySQL storage is unavailable; falling back to JSON. Reason: %s",
                exc,
                extra={
                    "host": mysql_config.get("host"),
                    "database": mysql_config.get("database"),
                    "fallback_file": json_path,
                },
            )
    return JSONFileStore(json_path)


@lru_cache
def get_configured_store(
    config_path: str, data_file: str, force_json_storage: bool = False
) -> StorageBackend:
    settings = Settings(
        STORAGE_CONFIG_PATH=config_path,
        DATA_FILE=data_file,
        FORCE_JSON_STORAGE=force_json_storage,
    )
    return build_storage_backend(settings)


def clear_storage_cache() -> None:
    get_configured_store.cache_clear()


def get_store(settings: Settings = Depends(get_settings)) -> StorageBackend:
    return get_configured_store(
        settings.storage_config_path,
        settings.data_file,
        settings.force_json_storage,
    )
