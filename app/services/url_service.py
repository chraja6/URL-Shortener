import re
from datetime import UTC, datetime

from app.config import Settings
from app.entities import ShortURL
from app.errors import AppError
from app.repositories.url_repository import URLRepository
from app.schemas import AliasAvailabilityResponse, URLCreate, URLResponse, URLUpdate
from app.services.code_generator import generate_short_code
from app.storage import AliasCollisionError, StorageBackend
from app.validators.alias_validator import validate_alias
from app.validators.url_validator import validate_destination_url


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _suggestion_seed(alias: str, min_length: int) -> str:
    seed = re.sub(r"[^A-Za-z0-9]", "", alias.strip())
    if not seed:
        seed = "link"
    if len(seed) < min_length:
        seed = f"{seed}link"
    return seed[:48]


class URLService:
    def __init__(self, store: StorageBackend, settings: Settings):
        self.repo = URLRepository(store)
        self.settings = settings

    def _to_response(self, entity: ShortURL) -> URLResponse:
        return URLResponse(
            shortCode=entity.short_code,
            shortUrl=f"{self.settings.base_url.rstrip('/')}/{entity.short_code}",
            longUrl=entity.long_url,
            title=entity.title,
            tags=entity.tags or [],
            expiresAt=entity.expires_at,
            disabled=entity.disabled_at is not None or entity.deleted_at is not None,
            createdAt=entity.created_at,
            updatedAt=entity.updated_at,
        )

    def suggest_aliases(self, alias: str, limit: int = 3) -> list[str]:
        seed = _suggestion_seed(alias, self.settings.alias_min_length)
        candidate_templates = [
            f"{seed}2",
            f"{seed}2026",
            f"{seed}link",
            f"my{seed}",
            f"go{seed}",
            f"{seed}url",
            f"{seed}now",
            f"{seed}1",
        ]
        suggestions: list[str] = []
        seen: set[str] = set()
        for candidate in candidate_templates:
            candidate = candidate[: self.settings.alias_max_length].strip("-_")
            normalized = candidate.lower()
            if normalized in seen:
                continue
            seen.add(normalized)
            try:
                validate_alias(
                    candidate,
                    min_length=self.settings.alias_min_length,
                    max_length=self.settings.alias_max_length,
                )
            except AppError:
                continue
            if self.repo.get_by_code(candidate) is None:
                suggestions.append(candidate)
            if len(suggestions) >= limit:
                break
        return suggestions

    def check_alias_availability(self, alias: str) -> AliasAvailabilityResponse:
        alias = alias.strip()
        try:
            validate_alias(
                alias,
                min_length=self.settings.alias_min_length,
                max_length=self.settings.alias_max_length,
            )
        except AppError as exc:
            return AliasAvailabilityResponse(
                alias=alias,
                available=False,
                reason=exc.code,
                message=exc.message,
                suggestions=self.suggest_aliases(alias),
            )

        if self.repo.get_by_code(alias) is not None:
            return AliasAvailabilityResponse(
                alias=alias,
                available=False,
                reason="alias_conflict",
                message="This keyword is already registered. Use another keyword.",
                suggestions=self.suggest_aliases(alias),
            )

        return AliasAvailabilityResponse(
            alias=alias,
            available=True,
            reason=None,
            message="This keyword is available.",
            suggestions=[],
        )

    def create_url(self, payload: URLCreate) -> URLResponse:
        long_url = validate_destination_url(payload.long_url, self.settings.url_max_length)
        expires_at = _aware(payload.expires_at)
        if expires_at is not None and expires_at <= _now():
            raise AppError(400, "invalid_expiration", "Expiration must be in the future")

        if payload.custom_alias:
            try:
                short_code = validate_alias(
                    payload.custom_alias,
                    min_length=self.settings.alias_min_length,
                    max_length=self.settings.alias_max_length,
                )
            except AppError as exc:
                if exc.code == "reserved_alias":
                    suggestions = ", ".join(self.suggest_aliases(payload.custom_alias))
                    message = exc.message
                    if suggestions:
                        message = f"{message} Suggestions: {suggestions}"
                    raise AppError(exc.status_code, exc.code, message) from exc
                raise

            try:
                return self._to_response(
                    self.repo.create(
                        short_code=short_code,
                        long_url=long_url,
                        expires_at=expires_at,
                        title=payload.title,
                        tags=payload.tags,
                    )
                )
            except AliasCollisionError as exc:
                suggestions = ", ".join(self.suggest_aliases(short_code))
                message = "This keyword is already registered. Use another keyword."
                if suggestions:
                    message = f"{message} Suggestions: {suggestions}"
                raise AppError(409, "alias_conflict", message) from exc

        for _ in range(self.settings.code_retry_limit):
            short_code = generate_short_code(self.settings.code_length)
            try:
                return self._to_response(
                    self.repo.create(
                        short_code=short_code,
                        long_url=long_url,
                        expires_at=expires_at,
                        title=payload.title,
                        tags=payload.tags,
                    )
                )
            except AliasCollisionError:
                continue
        raise AppError(503, "code_generation_failed", "Could not allocate a short code")

    def get_metadata(self, short_code: str) -> URLResponse:
        entity = self.repo.get_by_code(short_code)
        if entity is None or entity.deleted_at is not None:
            raise AppError(404, "not_found", "Short URL was not found")
        return self._to_response(entity)

    def get_redirect_target(self, short_code: str) -> ShortURL:
        entity = self.repo.get_by_code(short_code)
        if entity is None:
            raise AppError(404, "not_found", "Short URL was not found")
        if entity.deleted_at is not None or entity.disabled_at is not None:
            raise AppError(410, "gone", "Short URL is no longer available")
        expires_at = _aware(entity.expires_at)
        if expires_at is not None and expires_at <= _now():
            raise AppError(410, "expired", "Short URL has expired")
        return entity

    def update_url(self, short_code: str, payload: URLUpdate) -> URLResponse:
        entity = self.repo.get_by_code(short_code)
        if entity is None or entity.deleted_at is not None:
            raise AppError(404, "not_found", "Short URL was not found")
        expires_at = (
            _aware(payload.expires_at)
            if "expires_at" in payload.model_fields_set
            else entity.expires_at
        )
        if expires_at is not None and expires_at <= _now():
            raise AppError(400, "invalid_expiration", "Expiration must be in the future")
        updated = self.repo.update(
            entity,
            expires_at=expires_at,
            disabled=payload.disabled,
            title=payload.title if "title" in payload.model_fields_set else entity.title,
            tags=payload.tags if "tags" in payload.model_fields_set else entity.tags,
        )
        return self._to_response(updated)

    def delete_url(self, short_code: str) -> None:
        entity = self.repo.get_by_code(short_code)
        if entity is None or entity.deleted_at is not None:
            raise AppError(404, "not_found", "Short URL was not found")
        if not self.repo.delete(entity):
            raise AppError(404, "not_found", "Short URL was not found")
