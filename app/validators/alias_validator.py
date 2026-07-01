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


def is_reserved_alias(alias: str) -> bool:
    alias_lower = alias.lower()
    return alias_lower in RESERVED_ALIASES or any(
        alias_lower.startswith(f"{reserved}-") or alias_lower.startswith(f"{reserved}_")
        for reserved in RESERVED_ALIASES
    )


def validate_alias(alias: str, min_length: int = 3, max_length: int = 64) -> str:
    if alias != alias.strip():
        raise AppError(
            400, "invalid_alias", "Alias must not contain leading or trailing whitespace"
        )
    if len(alias) < min_length or len(alias) > max_length:
        raise AppError(400, "invalid_alias", "Alias length is outside the allowed range")
    if is_reserved_alias(alias):
        raise AppError(400, "reserved_alias", "This keyword is reserved. Use another keyword.")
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
