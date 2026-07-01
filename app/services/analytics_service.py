import hashlib
from collections import Counter
from datetime import UTC

from app.config import Settings
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas import AnalyticsResponse, RecentClick
from app.storage import StorageBackend


def _safe_header(value: str | None, max_length: int) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    return cleaned[:max_length] or None


class AnalyticsService:
    def __init__(self, store: StorageBackend, settings: Settings):
        self.store = store
        self.settings = settings
        self.repo = AnalyticsRepository(store)

    def record_click(
        self,
        *,
        short_url_id: str,
        referrer: str | None,
        user_agent: str | None,
        client_ip: str | None,
    ) -> None:
        ip_hash = None
        if client_ip:
            digest = hashlib.sha256(
                f"{self.settings.ip_hash_secret}:{client_ip}".encode()
            ).hexdigest()
            ip_hash = digest
        self.repo.record_click(
            short_url_id=short_url_id,
            referrer=_safe_header(referrer, 512),
            user_agent_summary=_safe_header(user_agent, 256),
            ip_hash=ip_hash,
        )

    def summarize(self, short_code: str, short_url_id: str) -> AnalyticsResponse:
        events = self.repo.recent_clicks(short_url_id, limit=1000)
        total = self.repo.count_clicks(short_url_id)

        by_day: Counter[str] = Counter()
        by_hour: Counter[str] = Counter()
        referrers: Counter[str] = Counter()
        agents: Counter[str] = Counter()
        for event in events:
            clicked = event.clicked_at
            if clicked.tzinfo is None:
                clicked = clicked.replace(tzinfo=UTC)
            by_day[clicked.strftime("%Y-%m-%d")] += 1
            by_hour[clicked.strftime("%Y-%m-%dT%H:00:00Z")] += 1
            referrers[event.referrer or "direct"] += 1
            agents[event.user_agent_summary or "unknown"] += 1

        recent = [
            RecentClick(
                clickedAt=event.clicked_at,
                referrer=event.referrer,
                userAgentSummary=event.user_agent_summary,
            )
            for event in events[:10]
        ]
        return AnalyticsResponse(
            shortCode=short_code,
            totalClicks=total,
            clicksByDay=dict(by_day),
            clicksByHour=dict(by_hour),
            referrerSummary=dict(referrers),
            userAgentSummary=dict(agents),
            recentClicks=recent,
        )
