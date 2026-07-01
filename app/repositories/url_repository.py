from datetime import datetime

from app.entities import ShortURL, utc_now
from app.storage import StorageBackend


class URLRepository:
    def __init__(self, store: StorageBackend):
        self.store = store

    def get_by_code(self, short_code: str) -> ShortURL | None:
        return self.store.get_url_by_code(short_code)

    def create(
        self,
        *,
        short_code: str,
        long_url: str,
        expires_at: datetime | None,
        title: str | None,
        tags: list[str],
    ) -> ShortURL:
        entity = ShortURL(
            short_code=short_code,
            long_url=long_url,
            expires_at=expires_at,
            title=title,
            tags=tags,
        )

        return self.store.create_url(entity)

    def update(
        self,
        entity: ShortURL,
        *,
        expires_at: datetime | None,
        disabled: bool | None,
        title: str | None,
        tags: list[str] | None,
    ) -> ShortURL:
        current = self.store.get_url_by_code(entity.short_code)
        if current is None:
            return entity
        current.expires_at = expires_at
        if title is not None:
            current.title = title
        if tags is not None:
            current.tags = tags
        if disabled is True and current.disabled_at is None:
            current.disabled_at = utc_now()
        if disabled is False:
            current.disabled_at = None
        current.updated_at = utc_now()
        return self.store.save_url(current)

    def soft_delete(self, entity: ShortURL) -> ShortURL:
        current = self.store.get_url_by_code(entity.short_code)
        if current is None:
            return entity
        current.deleted_at = utc_now()
        current.updated_at = utc_now()
        return self.store.save_url(current)

    def delete(self, entity: ShortURL) -> bool:
        return self.store.delete_url(entity.short_code)
