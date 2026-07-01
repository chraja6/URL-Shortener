import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import FileResponse, RedirectResponse

from app.config import Settings, get_settings
from app.errors import AppError
from app.schemas import (
    AliasAvailabilityResponse,
    AnalyticsResponse,
    URLCreate,
    URLResponse,
    URLUpdate,
)
from app.security.auth import require_api_key
from app.security.rate_limit import enforce_rate_limit
from app.services.analytics_service import AnalyticsService
from app.services.url_service import URLService
from app.storage import StorageBackend, get_configured_store, get_store

logger = logging.getLogger(__name__)

router = APIRouter()


def _client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else None


def _record_click_safely(
    short_url_id: str,
    referrer: str | None,
    user_agent: str | None,
    client_ip: str | None,
    settings: Settings,
) -> None:
    try:
        store = get_configured_store(
            settings.storage_config_path,
            settings.data_file,
            settings.force_json_storage,
        )
        AnalyticsService(store, settings).record_click(
            short_url_id=short_url_id,
            referrer=referrer,
            user_agent=user_agent,
            client_ip=client_ip,
        )
    except Exception:
        logger.warning(
            "Analytics write failed",
            extra={"short_url_id": short_url_id},
            exc_info=True,
        )


@router.post("/api/v1/urls", response_model=URLResponse, status_code=201)
def create_short_url(
    payload: URLCreate,
    request: Request,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> URLResponse:
    enforce_rate_limit(request, "create", settings.rate_limit_create_per_minute, settings)
    return URLService(store, settings).create_url(payload)


@router.get("/api/v1/aliases/{alias}/availability", response_model=AliasAvailabilityResponse)
def check_alias_availability(
    alias: str,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> AliasAvailabilityResponse:
    return URLService(store, settings).check_alias_availability(alias)


@router.get(
    "/api/v1/urls/{short_code}/analytics",
    response_model=AnalyticsResponse,
    dependencies=[Depends(require_api_key)],
)
def get_analytics(
    short_code: str,
    request: Request,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> AnalyticsResponse:
    enforce_rate_limit(request, "analytics", settings.rate_limit_analytics_per_minute, settings)
    url_service = URLService(store, settings)
    metadata = url_service.get_metadata(short_code)
    entity = url_service.repo.get_by_code(metadata.short_code)
    if entity is None:
        raise AppError(404, "not_found", "Short URL was not found")
    return AnalyticsService(store, settings).summarize(short_code, entity.id)


@router.get(
    "/api/v1/urls/{short_code}",
    response_model=URLResponse,
    dependencies=[Depends(require_api_key)],
)
def get_url_metadata(
    short_code: str,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> URLResponse:
    return URLService(store, settings).get_metadata(short_code)


@router.patch(
    "/api/v1/urls/{short_code}",
    response_model=URLResponse,
    dependencies=[Depends(require_api_key)],
)
def update_url(
    short_code: str,
    payload: URLUpdate,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> URLResponse:
    return URLService(store, settings).update_url(short_code, payload)


@router.delete(
    "/api/v1/urls/{short_code}",
    status_code=204,
    dependencies=[Depends(require_api_key)],
)
def delete_url(
    short_code: str,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> Response:
    URLService(store, settings).delete_url(short_code)
    return Response(status_code=204)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(store: StorageBackend = Depends(get_store)) -> dict[str, str]:
    store.ping()
    return {"status": "ready"}


@router.get("/api/v1/ui-config", include_in_schema=False)
def ui_config(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    config = {"defaultLongUrl": settings.ui_default_long_url}
    if settings.ui_prefill_api_key and settings.app_env.lower() != "prod":
        config["defaultApiKey"] = next(iter(settings.api_key_set), "")
    return config


@router.get("/", include_in_schema=False)
def root_ui() -> FileResponse:
    return ui()


@router.get("/ui", include_in_schema=False)
def ui() -> FileResponse:
    return FileResponse(Path(__file__).resolve().parents[1] / "static" / "index.html")


@router.get("/{short_code}")
def redirect_short_url(
    short_code: str,
    request: Request,
    background_tasks: BackgroundTasks,
    store: StorageBackend = Depends(get_store),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    enforce_rate_limit(request, "redirect", settings.rate_limit_redirect_per_minute, settings)
    entity = URLService(store, settings).get_redirect_target(short_code)
    background_tasks.add_task(
        _record_click_safely,
        entity.id,
        request.headers.get("referer"),
        request.headers.get("user-agent"),
        _client_ip(request),
        settings,
    )
    response = RedirectResponse(url=entity.long_url, status_code=302)
    response.headers["Cache-Control"] = "no-store"
    return response
