# Final Engineering Summary

## Plan And Rationale

The application has been refactored to support YAML-selected storage:

- MySQL storage when complete enabled database configuration exists in `storage.yaml`.
- JSON file storage as the default and fallback backend.
- Runtime fallback to JSON when MySQL cannot connect or authenticate.
- Automatic MySQL database and table creation during startup.
- Normal FastAPI application runtime from Command Prompt.
- Browser UI in addition to Swagger.
- One-click runner prompt for choosing JSON fallback when MySQL connection details are wrong.

JSON was chosen over CSV because the service stores nested data: tags, URL metadata, lifecycle timestamps, and click analytics. JSON keeps that data readable without fragile escaping or multiple related CSV files.

## Artifacts Produced

- FastAPI application under `app/`.
- Dual storage backend implementation in `app/storage.py`.
- Default storage config in `storage.yaml`.
- Serializable entities in `app/entities.py`.
- URL and alias validation modules.
- API-key auth and in-memory rate limiting.
- Create, redirect, analytics, management, health, readiness, Swagger, and UI routes.
- Browser UI at `app/static/index.html`.
- Automated tests under `tests/`.
- Documentation:
  - `README.md`
  - `ARCHITECTURE.md`
  - `AI_EXECUTION_LOG.md`
  - `FINAL_ENGINEERING_SUMMARY.md`

## Validation Performed

- `python -m pytest`: 53 passed.
- `python -m ruff check .`: all checks passed.
- `python -m coverage report -m`: 93% total coverage.

Test coverage includes:

- URL validator unit tests.
- Alias validator unit tests.
- Create and redirect integration tests.
- Analytics retrieval test.
- Duplicate alias rejection.
- Expired URL behavior.
- Disabled/deleted URL behavior.
- Unauthorized management request.
- Security-focused rejection cases for unsafe schemes, protocol-relative URLs, localhost/private IPs, CRLF, malformed encoding, overlong URLs, and invalid aliases.
- SQL injection-like alias rejection.
- Short-code collision retry behavior.
- Analytics failure containment during redirect.
- Health/readiness endpoints.
- UI availability.
- MySQL config selection.
- JSON fallback when MySQL is disabled, missing, or incomplete.
- Invalid YAML error handling.
- MySQL backend database bootstrap, table-backed persistence behavior, and invalid database-name handling with a fake driver adapter.

Known validation note:

- Python 3.14 emits dependency warnings from FastAPI/Starlette/Pydantic internals. The suite passes, but a production build should use a runtime version fully supported by the selected framework versions or upgrade the framework stack after compatibility review.

## How To Run

From Command Prompt:

```cmd
cd /d C:\Users\Poornachandar\Downloads\URL_Shortener
python -m pip install -r requirements.txt
set DATA_FILE=./data/url_shortener.json
set API_KEYS=dev-local-key
set BASE_URL=http://localhost:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open:

- UI: http://127.0.0.1:8000/ui
- Swagger: http://127.0.0.1:8000/docs

## Risks And Mitigations

- JSON file concurrency: protected by a process lock and atomic writes, but not suitable for multiple app processes writing the same file.
- MySQL production migrations are not included; database and table creation are automatic for prototype convenience.
- JSON scalability: fine for interview/local demos, but not for large analytics volume.
- SSRF via DNS rebinding: literal private/internal IPs and local hostnames are blocked, but public hostnames are not resolved and checked against private ranges.
- Analytics durability: background tasks are failure-tolerant but not durable queue jobs.
- Auth model: API-key protection is suitable for prototype review but not full tenant-aware authorization.
- Rate limiting: in-memory limits are per process and reset on restart.

## Trade-Offs

- Chose JSON to satisfy the no-database requirement and keep the app easy to inspect.
- Chose a single FastAPI-served HTML page instead of a separate frontend build pipeline.
- Chose soft delete to preserve analytics referential integrity.
- Chose 302 redirects as a broadly compatible default.
- Chose strict URL validation that may reject some legitimate internal or uncommon URLs because public URL shortening is abuse-prone.

## Future Hardening

- Move from JSON to a real database if concurrent writes or large analytics volume become necessary.
- Add scoped user authentication and key rotation.
- Add a durable analytics queue and retry/dead-letter handling.
- Add structured JSON logs and metrics.
- Add DNS resolution controls and network egress restrictions.
- Add retention jobs for analytics data.
- Add load tests and abuse testing.
