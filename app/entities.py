from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


def utc_now() -> datetime:
    return datetime.now(UTC)


def parse_dt(value: str | None) -> datetime | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def format_dt(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


@dataclass
class ShortURL:
    short_code: str
    long_url: str
    id: str = field(default_factory=lambda: str(uuid4()))
    title: str | None = None
    tags: list[str] = field(default_factory=list)
    expires_at: datetime | None = None
    disabled_at: datetime | None = None
    deleted_at: datetime | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    @classmethod
    def from_dict(cls, data: dict) -> "ShortURL":
        return cls(
            id=data["id"],
            short_code=data["short_code"],
            long_url=data["long_url"],
            title=data.get("title"),
            tags=data.get("tags") or [],
            expires_at=parse_dt(data.get("expires_at")),
            disabled_at=parse_dt(data.get("disabled_at")),
            deleted_at=parse_dt(data.get("deleted_at")),
            created_at=parse_dt(data.get("created_at")) or utc_now(),
            updated_at=parse_dt(data.get("updated_at")) or utc_now(),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "short_code": self.short_code,
            "long_url": self.long_url,
            "title": self.title,
            "tags": self.tags,
            "expires_at": format_dt(self.expires_at),
            "disabled_at": format_dt(self.disabled_at),
            "deleted_at": format_dt(self.deleted_at),
            "created_at": format_dt(self.created_at),
            "updated_at": format_dt(self.updated_at),
        }


@dataclass
class ClickEvent:
    id: int
    short_url_id: str
    clicked_at: datetime = field(default_factory=utc_now)
    referrer: str | None = None
    user_agent_summary: str | None = None
    ip_hash: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "ClickEvent":
        return cls(
            id=int(data["id"]),
            short_url_id=data["short_url_id"],
            clicked_at=parse_dt(data.get("clicked_at")) or utc_now(),
            referrer=data.get("referrer"),
            user_agent_summary=data.get("user_agent_summary"),
            ip_hash=data.get("ip_hash"),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "short_url_id": self.short_url_id,
            "clicked_at": format_dt(self.clicked_at),
            "referrer": self.referrer,
            "user_agent_summary": self.user_agent_summary,
            "ip_hash": self.ip_hash,
        }
