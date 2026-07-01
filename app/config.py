import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _csv_from_yaml(value: Any) -> Any:
    if isinstance(value, list):
        return ",".join(str(item) for item in value)
    return value


def _yaml_settings_path() -> str:
    return os.getenv("APP_CONFIG_PATH") or os.getenv("STORAGE_CONFIG_PATH") or "./storage.yaml"


def _load_yaml_settings(path: str) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8-sig") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        return {}

    app_config = data.get("app") or {}
    server_config = data.get("server") or {}
    security_config = data.get("security") or {}
    validation_config = data.get("validation") or {}
    rate_limit_config = data.get("rate_limits") or {}
    ui_config = data.get("ui") or {}
    storage_config = data.get("storage") or {}
    json_config = storage_config.get("json") or {}

    return {
        "APP_NAME": app_config.get("name"),
        "APP_ENV": app_config.get("env"),
        "BASE_URL": app_config.get("base_url"),
        "APP_HOST": server_config.get("host"),
        "PORT": server_config.get("port"),
        "STORAGE_CONFIG_PATH": path,
        "DATA_FILE": json_config.get("file"),
        "API_KEYS": _csv_from_yaml(security_config.get("api_keys")),
        "CORS_ALLOWED_ORIGINS": _csv_from_yaml(security_config.get("cors_allowed_origins")),
        "IP_HASH_SECRET": security_config.get("ip_hash_secret"),
        "MAX_REQUEST_BYTES": security_config.get("max_request_bytes"),
        "URL_MAX_LENGTH": validation_config.get("url_max_length"),
        "ALIAS_MIN_LENGTH": validation_config.get("alias_min_length"),
        "ALIAS_MAX_LENGTH": validation_config.get("alias_max_length"),
        "CODE_LENGTH": validation_config.get("code_length"),
        "CODE_RETRY_LIMIT": validation_config.get("code_retry_limit"),
        "RATE_LIMIT_CREATE_PER_MINUTE": rate_limit_config.get("create_per_minute"),
        "RATE_LIMIT_ANALYTICS_PER_MINUTE": rate_limit_config.get("analytics_per_minute"),
        "RATE_LIMIT_REDIRECT_PER_MINUTE": rate_limit_config.get("redirect_per_minute"),
        "UI_DEFAULT_LONG_URL": ui_config.get("default_long_url"),
        "UI_PREFILL_API_KEY": ui_config.get("prefill_api_key"),
    }


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(default="AI-Assisted URL Shortener", alias="APP_NAME")
    app_env: str = Field(default="local", alias="APP_ENV")
    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="PORT")
    base_url: str = Field(default="http://localhost:8000", alias="BASE_URL")
    app_config_path: str = Field(default="./storage.yaml", alias="APP_CONFIG_PATH")
    storage_config_path: str = Field(default="./storage.yaml", alias="STORAGE_CONFIG_PATH")
    force_json_storage: bool = Field(default=False, alias="FORCE_JSON_STORAGE")
    data_file: str = Field(default="./data/url_shortener.json", alias="DATA_FILE")
    api_keys: str = Field(default="dev-local-key", alias="API_KEYS")
    cors_allowed_origins: str = Field(default="", alias="CORS_ALLOWED_ORIGINS")
    ip_hash_secret: str = Field(default="dev-change-me", alias="IP_HASH_SECRET")

    max_request_bytes: int = Field(default=8192, alias="MAX_REQUEST_BYTES")
    url_max_length: int = Field(default=2048, alias="URL_MAX_LENGTH")
    alias_min_length: int = Field(default=3, alias="ALIAS_MIN_LENGTH")
    alias_max_length: int = Field(default=64, alias="ALIAS_MAX_LENGTH")
    code_length: int = Field(default=7, alias="CODE_LENGTH")
    code_retry_limit: int = Field(default=8, alias="CODE_RETRY_LIMIT")

    rate_limit_create_per_minute: int = Field(default=30, alias="RATE_LIMIT_CREATE_PER_MINUTE")
    rate_limit_analytics_per_minute: int = Field(
        default=60, alias="RATE_LIMIT_ANALYTICS_PER_MINUTE"
    )
    rate_limit_redirect_per_minute: int = Field(default=120, alias="RATE_LIMIT_REDIRECT_PER_MINUTE")
    ui_default_long_url: str = Field(
        default="https://example.com/docs?source=ui", alias="UI_DEFAULT_LONG_URL"
    )
    ui_prefill_api_key: bool = Field(default=False, alias="UI_PREFILL_API_KEY")

    @field_validator("force_json_storage", mode="before")
    @classmethod
    def clean_force_json_storage(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    @property
    def api_key_set(self) -> set[str]:
        return {key.strip() for key in self.api_keys.split(",") if key.strip()}

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env.lower() == "prod":
            if not self.api_key_set or self.api_keys == "dev-local-key":
                raise ValueError("API_KEYS must be set to production values when APP_ENV=prod")
            local_hash_secret = "dev-" + "change-me"
            if self.ip_hash_secret == local_hash_secret:
                raise ValueError(
                    "IP_HASH_SECRET must be set to a production value when APP_ENV=prod"
                )
        return self


def load_settings() -> Settings:
    yaml_values = {
        key: value
        for key, value in _load_yaml_settings(_yaml_settings_path()).items()
        if value is not None
    }
    for field_name, field in Settings.model_fields.items():
        alias = field.alias or field_name
        if alias in os.environ:
            yaml_values[alias] = os.environ[alias]
    return Settings(**yaml_values)


@lru_cache
def get_settings() -> Settings:
    return load_settings()
