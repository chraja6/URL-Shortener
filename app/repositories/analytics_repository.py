from app.entities import ClickEvent
from app.storage import StorageBackend


class AnalyticsRepository:
    def __init__(self, store: StorageBackend):
        self.store = store

    def record_click(
        self,
        *,
        short_url_id: str,
        referrer: str | None,
        user_agent_summary: str | None,
        ip_hash: str | None,
    ) -> None:
        self.store.record_click_event(
            short_url_id=short_url_id,
            referrer=referrer,
            user_agent_summary=user_agent_summary,
            ip_hash=ip_hash,
        )

    def count_clicks(self, short_url_id: str) -> int:
        return self.store.count_clicks(short_url_id)

    def recent_clicks(self, short_url_id: str, limit: int = 1000) -> list[ClickEvent]:
        return self.store.recent_click_events(short_url_id, limit)
