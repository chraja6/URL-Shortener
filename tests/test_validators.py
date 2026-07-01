import pytest

from app.errors import AppError
from app.validators.alias_validator import validate_alias
from app.validators.url_validator import validate_destination_url


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,hi",
        "file:///etc/passwd",
        "//example.com/path",
        "http://localhost/test",
        "http://127.0.0.1/test",
        "http://10.0.0.1/test",
        "http://169.254.169.254/latest/meta-data",
        "http://example.com/%0d%0aSet-Cookie:x=y",
        "http://example.com/%zz",
        "http://user:pass@example.com",
        " http://example.com",
        "http://example.com\r\nLocation: http://evil.test",
        "http://[::1]/",
    ],
)
def test_rejects_unsafe_urls(url: str) -> None:
    with pytest.raises(AppError):
        validate_destination_url(url)


def test_normalizes_safe_url() -> None:
    assert validate_destination_url("HTTPS://Example.COM/a?b=1#frag") == "https://example.com/a?b=1#frag"


def test_rejects_overlong_url() -> None:
    with pytest.raises(AppError):
        validate_destination_url("https://example.com/" + "a" * 2050)


@pytest.mark.parametrize(
    "alias",
    [
        "api",
        "docs",
        "login-1",
        "admin_panel",
        "bad/path",
        "bad.alias",
        "bad alias",
        "bad%2falias",
        "ab",
        "a" * 65,
    ],
)
def test_rejects_invalid_aliases(alias: str) -> None:
    with pytest.raises(AppError):
        validate_alias(alias)


def test_accepts_safe_alias() -> None:
    assert validate_alias("Campaign_2026-01") == "Campaign_2026-01"
