from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class URLCreate(BaseModel):
    long_url: str = Field(alias="longUrl")
    custom_alias: Optional[str] = Field(default=None, alias="customAlias")
    expires_at: Optional[datetime] = Field(default=None, alias="expiresAt")
    title: Optional[str] = Field(default=None, max_length=200)
    tags: list[str] = Field(default_factory=list, max_length=10)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, tags: list[str]) -> list[str]:
        cleaned = []
        for tag in tags:
            value = tag.strip()
            if not value:
                continue
            if len(value) > 40:
                raise ValueError("tags must be 40 characters or fewer")
            cleaned.append(value)
        return cleaned


class URLUpdate(BaseModel):
    expires_at: Optional[datetime] = Field(default=None, alias="expiresAt")
    disabled: Optional[bool] = None
    title: Optional[str] = Field(default=None, max_length=200)
    tags: Optional[list[str]] = Field(default=None, max_length=10)

    model_config = ConfigDict(populate_by_name=True)


class URLResponse(BaseModel):
    short_code: str = Field(alias="shortCode")
    short_url: str = Field(alias="shortUrl")
    long_url: str = Field(alias="longUrl")
    title: Optional[str] = None
    tags: list[str]
    expires_at: Optional[datetime] = Field(alias="expiresAt")
    disabled: bool
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class AliasAvailabilityResponse(BaseModel):
    alias: str
    available: bool
    reason: Optional[str] = None
    message: str
    suggestions: list[str]


class RecentClick(BaseModel):
    clicked_at: datetime = Field(alias="clickedAt")
    referrer: Optional[str] = None
    user_agent_summary: Optional[str] = Field(default=None, alias="userAgentSummary")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class AnalyticsResponse(BaseModel):
    short_code: str = Field(alias="shortCode")
    total_clicks: int = Field(alias="totalClicks")
    clicks_by_day: dict[str, int] = Field(alias="clicksByDay")
    clicks_by_hour: dict[str, int] = Field(alias="clicksByHour")
    referrer_summary: dict[str, int] = Field(alias="referrerSummary")
    user_agent_summary: dict[str, int] = Field(alias="userAgentSummary")
    recent_clicks: list[RecentClick] = Field(alias="recentClicks")

    model_config = ConfigDict(populate_by_name=True)
