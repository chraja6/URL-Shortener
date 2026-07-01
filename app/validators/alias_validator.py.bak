import re

from app.errors import AppError

RESERVED_ALIASES = {
    "api",
    "health",
    "ready",
    "docs",
    "openapi.json",
    "admin",
    "login",
    "logout",
    "metrics",
}

ALIAS_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def validate_alias(alias: str, min_length: int = 3, max_length: int = 64) -> str:
    if alias != alias.strip():
        raise AppError(
            400, "invalid_alias", "Alias must not contain leading or trailing whitespace"
        )
    if len(alias) < min_length or len(alias) > max_length:
        raise AppError(400, "invalid_alias", "Alias length is outside the allowed range")
    if alias.lower() in RESERVED_ALIASES:
        raise AppError(400, "reserved_alias", "Alias is reserved")
    if "/" in alias or "\\" in alias or "." in alias:
        raise AppError(400, "invalid_alias", "Alias contains unsupported path characters")
    if "%" in alias or any(ord(ch) < 32 or ord(ch) == 127 for ch in alias):
        raise AppError(400, "invalid_alias", "Alias contains unsafe characters")
    if not ALIAS_PATTERN.fullmatch(alias):
        raise AppError(
            400,
            "invalid_alias",
            "Alias may only contain letters, numbers, dash, and underscore",
        )
    return alias
