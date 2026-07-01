from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI-Assisted URL Shortener"
    app_env: str = Field(default="local", alias="APP_ENV")
    base_url: str = Field(default="http://localhost:8000", alias="BASE_URL")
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

    @property
    def api_key_set(self) -> set[str]:
        return {key.strip() for key in self.api_keys.split(",") if key.strip()}

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
