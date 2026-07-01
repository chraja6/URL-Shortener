# Architecture Overview

## Requirement Understanding

Problem statement: build a URL shortener that can create, redirect, manage, and analyze links while demonstrating engineer-led AI-assisted execution. The current storage requirement is to support YAML-selected MySQL storage with JSON as fallback/default storage.

In scope:

- Create short URLs with generated codes or validated custom aliases.
- Redirect by short code.
- Expiration, disable, and soft delete states.
- Analytics for total clicks, time buckets, recent clicks, referrer summary, and user-agent summary.
- API-key protection for management and analytics retrieval.
- Defensive URL and alias validation.
- YAML-based storage selection.
- MySQL persistence when complete enabled database configuration is present.
- JSON file persistence when MySQL is disabled, missing, or incomplete.
- Swagger and browser UI testing.
- Automated tests and documentation.

Out of scope:

- Multi-tenant accounts and user dashboards.
- Billing, campaign management, QR codes, or branded domains.
- High-concurrency database guarantees.
- Distributed deployment and production infrastructure.

Assumptions:

- Create and redirect are public but rate limited.
- Analytics retrieval is protected because it may expose behavioral metadata.
- Delete is implemented as soft delete.
- Disabled or deleted links return 410 on redirect.
- IPs are hashed with a secret before storage.

Acceptance criteria:

- App runs with `python -m uvicorn app.main:app`.
- Data persists to MySQL or JSON depending on `storage.yaml`.
- `/docs` exposes Swagger.
- `/ui` exposes a browser-based testing UI.
- Unsafe URLs and aliases are rejected.
- Alias collisions are handled safely.
- Analytics failures do not break redirects.
- Management APIs require `X-API-Key`.
- Tests and lint pass.

## Components

- `app/main.py`: application factory, startup, OpenAPI, middleware, CORS.
- `app/api/routes.py`: HTTP endpoints, UI route, and dependency wiring.
- `app/storage.py`: storage backend selector plus JSON and MySQL implementations.
- `app/entities.py`: serializable link and click event entities.
- `app/services/url_service.py`: create, redirect lookup, metadata, update, delete business rules.
- `app/services/analytics_service.py`: analytics write and summarization.
- `app/repositories/*`: JSON persistence boundary.
- `app/validators/*`: URL and alias validation.
- `app/security/*`: API-key auth and in-memory rate limiting.
- `app/static/index.html`: browser UI.
- `tests/*`: unit, integration, security, UI, and reliability tests.

## Control Flow

Create:

1. Request enters middleware, receives a request ID, and body size is checked.
2. Route applies create rate limit.
3. URL validator normalizes and blocks unsafe destinations.
4. Alias validator checks custom alias or service generates a random code.
5. Repository writes to the JSON store with collision protection.
6. Response returns short URL metadata.

Redirect:

1. Route applies redirect rate limit.
2. Service finds link by short code.
3. Service rejects missing, deleted, disabled, or expired links.
4. Route returns a 302 `Location` pointing to the validated stored URL.
5. Analytics write runs as a background task and is caught/logged on failure.

Management and analytics:

1. `X-API-Key` is validated in constant time.
2. Metadata, patch, delete, or analytics service executes.
3. Responses expose only intended fields.

UI:

1. `/ui` serves a static HTML page.
2. The page calls the same public APIs used by Swagger and curl.
3. The API key field is used for management and analytics calls.

## Storage Selection

The app reads `storage.yaml` on startup. MySQL is selected only when:

- `storage.mysql.enabled` is `true`
- `host` is present
- `database` is present
- `user` is present
- `password` is present

Otherwise, the app uses JSON storage.

## JSON Data Model

Storage file:

```text
./data/url_shortener.json
```

Shape:

```json
{
  "urls": {
    "docs_demo": {
      "id": "uuid",
      "short_code": "docs_demo",
      "long_url": "https://example.com/docs",
      "title": "Docs",
      "tags": ["demo"],
      "expires_at": null,
      "disabled_at": null,
      "deleted_at": null,
      "created_at": "2026-07-01T10:00:00Z",
      "updated_at": "2026-07-01T10:00:00Z"
    }
  },
  "clicks": [],
  "next_click_id": 1
}
```

Reliability controls:

- File is created on startup if missing.
- Writes are protected by a process-level lock.
- Writes are atomic: save temporary JSON, then replace the original file.
- Alias uniqueness is enforced before writing.
- Generated code collisions retry with a bounded limit.

## Security Controls

- Trusted URL parsing through `urllib.parse.urlsplit`.
- Only `http` and `https` schemes are allowed.
- Protocol-relative URLs are rejected.
- Raw and percent-decoded control characters are rejected.
- Malformed percent encoding is rejected.
- Embedded credentials and `@` in the authority are rejected.
- Empty hosts, localhost, local suffixes, private IPs, loopback, link-local, multicast, reserved, and unspecified addresses are rejected.
- Hostnames are normalized to IDNA ASCII where practical.
- Aliases allow only letters, numbers, dash, and underscore with length limits and reserved words.
- API keys are read from environment variables and compared with `secrets.compare_digest`.
- Request body size is limited.
- Error responses are structured and generic.
- CORS is disabled unless allowed origins are explicitly configured.
- Logs avoid API keys and full sensitive headers.

## Trade-Offs

- JSON storage is easy to run and inspect, but it is not appropriate for high-write production workloads.
- In-memory rate limiting is simple but per process.
- BackgroundTasks are sufficient for prototype analytics reliability; production should use a durable queue.
- Python aggregation of analytics is simple for a prototype; high-volume systems should precompute counters.
- Strict URL validation may reject some legitimate internal or uncommon URLs because public URL shortening is abuse-prone.

## Task Decomposition

| Task | Intent | Context and constraints | Acceptance criteria | Validation | AI assistance and human sign-off |
| --- | --- | --- | --- | --- | --- |
| 1. Architecture design | Define service boundaries | FastAPI application with JSON storage | Modular routes/services/repositories/validators | Architecture doc and code layout | AI drafted options; engineer chose JSON app runtime |
| 2. API contract design | Define external behavior | OpenAPI generated by FastAPI | Create, redirect, analytics, management, health endpoints | Integration tests and Swagger | AI suggested endpoint set; engineer aligned with assignment |
| 3. Data model design | Persist links and clicks | JSON file must handle nested metadata | `urls`, `clicks`, and `next_click_id` | Tests and JSON review | AI drafted schema; engineer added atomic write design |
| 4. URL validation/security module | Block unsafe destinations | Must avoid manual parsing | Dedicated validator rejects malicious cases | Security tests | AI listed cases; engineer implemented parser-based checks |
| 5. Short code generation | Generate unique codes | Collision-safe bounded retries | Retry on JSON collision | Collision retry test | AI suggested secrets-based generation; engineer kept retry bounded |
| 6. Create-short-url API | Store validated links | Public but rate limited | 201 with short URL metadata | Integration tests | AI drafted route; engineer moved logic into service |
| 7. Redirect API | Resolve and redirect safely | Analytics must not break redirect | 302 for active links, 404/410 otherwise | Redirect and failure tests | AI drafted flow; engineer added failure containment |
| 8. Analytics recording | Capture minimal click data | Avoid excessive personal data | Hash IP, sanitize headers | Analytics integration test | AI suggested fields; engineer reduced stored data |
| 9. Analytics retrieval API | Return useful summaries | Protected endpoint | Totals, time buckets, recent clicks | Integration test | AI drafted response; engineer scoped privacy-light output |
| 10. Management APIs | Support lifecycle operations | Protected with API key | Get, patch, delete | Auth and lifecycle tests | AI drafted CRUD; engineer chose soft delete |
| 11. Auth/API key protection | Protect sensitive endpoints | Prototype auth only | Missing/invalid key returns 401 | Unauthorized test | AI suggested middleware; engineer used dependency |
| 12. Rate limiting | Reduce abuse | No external cache | Limits apply in memory | Code review and tests | AI drafted limiter; engineer simplified to local app runtime |
| 13. Error handling | Consistent client responses | Avoid internal detail leaks | Structured error envelope | Tests assert error codes | AI drafted error class; engineer added request ID |
| 14. Logging/observability | Basic production signals | No secrets in logs | Request IDs and safe warning logs | Manual review | AI suggested structured logs; engineer kept simple logging |
| 15. Tests | Prove behavior | Unit, integration, security, reliability | 44 tests pass | `python -m pytest` | AI generated cases; engineer fixed gaps and ran suite |
| 16. Local app setup | Easy Command Prompt run | No Docker | Uvicorn command and `.env` | Smoke and docs | AI drafted commands; engineer verified |
| 17. Browser UI | Manual functionality testing | Must coexist with Swagger | `/ui` serves usable test UI | UI route test and manual smoke | AI drafted UI; engineer wired real API calls |
| 18. Final review/risk summary | Explain readiness and gaps | No perfect-security claims | Risks and hardening steps named | Final summary | AI assisted summary; engineer retained sign-off |
