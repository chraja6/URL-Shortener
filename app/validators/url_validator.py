import ipaddress
import re
from urllib.parse import unquote, urlsplit, urlunsplit

from app.errors import AppError

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {"localhost"}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home", ".lan")
MALFORMED_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _reject_unsafe_host(hostname: str) -> str:
    host = hostname.strip().rstrip(".").lower()
    if not host:
        raise AppError(400, "invalid_url", "URL host is required")
    if host in BLOCKED_HOSTNAMES or host.endswith(BLOCKED_SUFFIXES):
        raise AppError(400, "blocked_url_host", "URL host is not allowed")

    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        try:
            ascii_host = host.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise AppError(400, "invalid_url", "URL host is malformed") from exc
        if ascii_host in BLOCKED_HOSTNAMES or ascii_host.endswith(BLOCKED_SUFFIXES):
            raise AppError(400, "blocked_url_host", "URL host is not allowed") from None
        return ascii_host

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        raise AppError(400, "blocked_url_host", "URL host is not allowed")
    return str(ip)


def validate_destination_url(raw_url: str, max_length: int = 2048) -> str:
    if raw_url is None:
        raise AppError(400, "invalid_url", "URL is required")
    if raw_url != raw_url.strip():
        raise AppError(400, "invalid_url", "URL must not contain leading or trailing whitespace")
    if len(raw_url) > max_length:
        raise AppError(400, "url_too_long", "URL exceeds the maximum allowed length")
    if raw_url.startswith("//"):
        raise AppError(400, "invalid_url", "Protocol-relative URLs are not allowed")
    if "\\" in raw_url:
        raise AppError(400, "invalid_url", "Backslashes are not allowed in URLs")
    if _has_control_chars(raw_url) or MALFORMED_PERCENT.search(raw_url):
        raise AppError(400, "invalid_url", "URL contains unsafe characters")

    decoded_once = unquote(raw_url)
    if _has_control_chars(decoded_once) or "\r" in decoded_once or "\n" in decoded_once:
        raise AppError(400, "invalid_url", "URL contains encoded control characters")

    parsed = urlsplit(raw_url)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise AppError(400, "invalid_url_scheme", "Only http and https URLs are allowed")
    if not parsed.netloc or not parsed.hostname:
        raise AppError(400, "invalid_url", "URL host is required")
    if parsed.username or parsed.password or "@" in parsed.netloc:
        raise AppError(400, "invalid_url", "URLs with embedded credentials are not allowed")
    if any(ch.isspace() for ch in parsed.netloc):
        raise AppError(400, "invalid_url", "URL host contains whitespace")

    try:
        port = parsed.port
    except ValueError as exc:
        raise AppError(400, "invalid_url", "URL port is malformed") from exc

    ascii_host = _reject_unsafe_host(parsed.hostname)
    netloc = (
        f"[{ascii_host}]"
        if ":" in ascii_host and not ascii_host.startswith("[")
        else ascii_host
    )
    if port is not None:
        netloc = f"{netloc}:{port}"

    return urlunsplit(
        (scheme, netloc, parsed.path or "", parsed.query or "", parsed.fragment or "")
    )
