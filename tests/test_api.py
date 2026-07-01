import json
from datetime import UTC, datetime, timedelta

import pytest

from app.api import routes
from app.storage import get_configured_store


def _create(client, **overrides):
    payload = {"longUrl": "https://example.com/path?x=1", **overrides}
    return client.post("/api/v1/urls", json=payload)


def test_create_redirect_and_analytics(client, api_key_headers) -> None:
    create_response = _create(client, customAlias="launch_1", title="Launch")
    assert create_response.status_code == 201
    body = create_response.json()
    assert body["shortCode"] == "launch_1"
    assert body["shortUrl"] == "http://testserver/launch_1"

    redirect_response = client.get(
        "/launch_1",
        headers={"user-agent": "pytest", "referer": "https://referrer.example"},
        follow_redirects=False,
    )
    assert redirect_response.status_code == 302
    assert redirect_response.headers["location"] == "https://example.com/path?x=1"

    analytics_response = client.get("/api/v1/urls/launch_1/analytics", headers=api_key_headers)
    assert analytics_response.status_code == 200
    analytics = analytics_response.json()
    assert analytics["totalClicks"] == 1
    assert analytics["referrerSummary"]["https://referrer.example"] == 1


def test_duplicate_alias_is_rejected(client) -> None:
    assert _create(client, customAlias="same_alias").status_code == 201
    response = _create(client, customAlias="same_alias")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "alias_conflict"
    assert "already registered" in response.json()["error"]["message"]


def test_alias_availability_uses_active_store(client) -> None:
    assert _create(client, customAlias="stored_alias").status_code == 201

    response = client.get("/api/v1/aliases/stored_alias/availability")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["reason"] == "alias_conflict"
    assert body["suggestions"]


def test_alias_availability_rejects_reserved_with_suggestions(client) -> None:
    response = client.get("/api/v1/aliases/login-1/availability")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["reason"] == "reserved_alias"
    assert "reserved" in body["message"]
    assert body["suggestions"]


def test_alias_availability_allows_unused_keyword(client) -> None:
    response = client.get("/api/v1/aliases/brand2026/availability")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["reason"] is None
    assert body["suggestions"] == []


def test_create_reserved_alias_returns_suggestion_message(client) -> None:
    response = _create(client, customAlias="login")

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "reserved_alias"
    assert "Suggestions:" in body["error"]["message"]


def test_management_requires_api_key(client) -> None:
    assert _create(client, customAlias="private_link").status_code == 201
    response = client.get("/api/v1/urls/private_link")
    assert response.status_code == 401


def test_metadata_patch_and_delete(client, api_key_headers) -> None:
    assert _create(client, customAlias="managed").status_code == 201
    patch_response = client.patch(
        "/api/v1/urls/managed",
        headers=api_key_headers,
        json={"disabled": True, "title": "Disabled"},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["disabled"] is True

    redirect_response = client.get("/managed", follow_redirects=False)
    assert redirect_response.status_code == 410
    assert redirect_response.headers["cache-control"] == "no-store"

    delete_response = client.delete("/api/v1/urls/managed", headers=api_key_headers)
    assert delete_response.status_code == 204
    metadata_response = client.get("/api/v1/urls/managed", headers=api_key_headers)
    assert metadata_response.status_code == 404


def test_delete_removes_entry_from_json_store(client, api_key_headers, settings) -> None:
    assert _create(client, customAlias="json_delete").status_code == 201

    delete_response = client.delete("/api/v1/urls/json_delete", headers=api_key_headers)

    assert delete_response.status_code == 204
    with open(settings.data_file, encoding="utf-8") as handle:
        data = json.load(handle)
    assert "json_delete" not in data["urls"]


def test_expired_url_returns_gone(client, settings) -> None:
    future = (datetime.now(UTC) + timedelta(seconds=30)).isoformat()
    assert _create(client, customAlias="expires", expiresAt=future).status_code == 201
    store = get_configured_store(settings.storage_config_path, settings.data_file)
    entity = store.get_url_by_code("expires")
    assert entity is not None
    entity.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    store.save_url(entity)
    redirect_response = client.get("/expires", follow_redirects=False)
    assert redirect_response.status_code == 410

    past = (datetime.now(UTC) - timedelta(seconds=30)).isoformat()
    response = client.post(
        "/api/v1/urls",
        json={"longUrl": "https://example.org", "customAlias": "past", "expiresAt": past},
    )
    assert response.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"longUrl": "javascript:alert(1)"},
        {"longUrl": "data:text/html,hi"},
        {"longUrl": "file:///tmp/a"},
        {"longUrl": "//evil.example"},
        {"longUrl": "http://localhost"},
        {"longUrl": "http://192.168.1.1"},
        {"longUrl": "http://example.com/%0aInjected: yes"},
        {"longUrl": "https://example.com/" + "a" * 2100},
        {"longUrl": "https://example.com", "customAlias": "bad/alias"},
        {"longUrl": "https://example.com", "customAlias": "login-1"},
        {"longUrl": "https://example.com", "customAlias": "x'; drop table short_urls; --"},
    ],
)
def test_security_rejections(client, payload) -> None:
    response = client.post("/api/v1/urls", json=payload)
    assert response.status_code in {400, 422}


def test_code_collision_retry(client, monkeypatch) -> None:
    codes = iter(["COLLIDE", "COLLIDE", "UNIQUE1"])
    monkeypatch.setattr("app.services.url_service.generate_short_code", lambda length: next(codes))

    first = _create(client)
    second = _create(client, longUrl="https://example.org")
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["shortCode"] == "UNIQUE1"


def test_analytics_failure_does_not_break_redirect(client, monkeypatch) -> None:
    assert _create(client, customAlias="no_analytics_break").status_code == 201

    def fail_record(*args, **kwargs):
        raise RuntimeError("simulated analytics outage")

    monkeypatch.setattr(routes.AnalyticsService, "record_click", fail_record)
    response = client.get("/no_analytics_break", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["cache-control"] == "no-store"


def test_health_and_ready(client) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200


def test_ui_is_available(client) -> None:
    response = client.get("/ui")
    assert response.status_code == 200
    assert "URL Shortener Test UI" in response.text


def test_ui_config_exposes_only_non_secret_defaults(client) -> None:
    response = client.get("/api/v1/ui-config")

    assert response.status_code == 200
    body = response.json()
    assert body == {"defaultLongUrl": "https://example.com/docs?source=ui"}
    assert "api" not in "".join(body).lower()


def test_ui_config_can_prefill_api_key_only_outside_prod(settings) -> None:
    settings.ui_prefill_api_key = True

    local_config = routes.ui_config(settings)

    assert local_config["defaultApiKey"] == "test-key"

    settings.app_env = "prod"
    prod_config = routes.ui_config(settings)

    assert "defaultApiKey" not in prod_config
