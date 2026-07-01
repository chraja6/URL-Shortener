import secrets

from fastapi import Depends
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.errors import AppError

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    if not api_key:
        raise AppError(401, "unauthorized", "Valid API key is required")
    if not any(secrets.compare_digest(api_key, expected) for expected in settings.api_key_set):
        raise AppError(401, "unauthorized", "Valid API key is required")
