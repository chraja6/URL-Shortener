# AI-Assisted Execution Log

This project treats AI as an engineering assistant, not an autonomous owner. The engineer remains accountable for correctness, security, maintainability, validation, and final review.

## Secure AI Usage Rules

- Do not paste secrets, real credentials, private keys, tokens, or production logs into AI.
- Review all generated code before accepting it.
- Run tests and quality gates; do not rely on generated reasoning alone.
- Prefer small, traceable changes over broad unexplained rewrites.
- Require human approval for high-impact changes such as storage, auth, or destructive operations.
- Keep traceability between requirement, code, tests, and documentation.

## Greenfield Scenario

Scenario: build the initial URL shortener service with create, redirect, analytics, management, health APIs, Swagger, and a browser testing UI.

Initial requirement interpretation:

- Build a reviewable prototype, not only source code.
- Demonstrate AI-assisted engineering with task decomposition, validation evidence, security review, and final summary.
- Prioritize defensive URL validation, collision safety, reliable redirects, and privacy-aware analytics.
- Revised runtime: run as a normal application, store data in JSON, and provide a UI for testing.

Architecture proposal:

- FastAPI application with thin routes.
- Services for business rules.
- Repositories for data access.
- Atomic JSON file store.
- Dedicated validators for URLs and aliases.
- Static HTML test UI served by FastAPI.

API design:

- `POST /api/v1/urls`
- `GET /{shortCode}`
- `GET /api/v1/urls/{shortCode}/analytics`
- `GET /api/v1/urls/{shortCode}`
- `PATCH /api/v1/urls/{shortCode}`
- `DELETE /api/v1/urls/{shortCode}`
- `GET /health`
- `GET /ready`
- `GET /ui`

Data model design:

- JSON object with `urls`, `clicks`, and `next_click_id`.
- URL records store destination, metadata, expiration, disabled/deleted state, and timestamps.
- Click events store timestamp, sanitized referrer and user-agent summaries, and hashed IP.

Implementation steps:

1. Created FastAPI service structure.
2. Added configuration and JSON file storage.
3. Added serializable entities.
4. Built URL and alias validators.
5. Built repositories and services.
6. Added auth, rate limiting, middleware, and routes.
7. Added browser UI.
8. Added tests.
9. Ran tests and lint.
10. Updated documentation and final summary.

Tests added:

- URL validator tests.
- Alias validator tests.
- Create, redirect, analytics, metadata, patch, delete tests.
- Unauthorized management test.
- Duplicate alias test.
- Expired URL behavior test.
- Security rejection tests.
- Code collision retry test.
- Analytics failure containment test.
- Health/readiness tests.
- UI availability test.

Validation performed:

- `python -m pytest`: 52 passed.
- `python -m ruff check .`: all checks passed.
- `python -m coverage report -m`: 93% total coverage.

AI prompts summarized:

- "Normalize the assignment into requirements, scope, assumptions, and acceptance criteria."
- "Design a modular FastAPI URL shortener with defensive validation."
- "Refactor storage from PostgreSQL to JSON file persistence."
- "Generate security-focused test cases for malicious URL and alias inputs."
- "Build a simple UI to test create, redirect, analytics, update, and delete."
- "Review the implementation for reliability gaps and documentation gaps."

Human review decision:

- Accepted the modular architecture.
- Edited generated ideas to avoid excessive abstraction.
- Replaced database/container assumptions with normal app plus JSON storage.
- Rejected claims of full production readiness.
- Added explicit limitations for DNS rebinding, JSON concurrency, auth hardening, and analytics durability.

## Brownfield Scenario

Chosen scenario: convert the service from PostgreSQL/Docker runtime assumptions to a normal application using JSON storage and a browser UI.

Existing behavior:

- The first version used SQLAlchemy models, Docker Compose, PostgreSQL, and Redis-oriented setup instructions.

Problem or enhancement:

- User requested no Docker, JSON/CSV instead of PostgreSQL, and a UI in addition to Swagger.

Impacted modules:

- `app/config.py`
- `app/storage.py`
- `app/entities.py`
- `app/repositories/*`
- `app/services/*`
- `app/api/routes.py`
- `app/static/index.html`
- `tests/*`
- Documentation files

Data flow impact:

- Persistence now reads and writes `DATA_FILE`.
- Repository methods still provide the same service contract.
- API responses and endpoint behavior remain the same.
- UI calls the same HTTP APIs used by Swagger.

Risk assessment:

- JSON storage lowers operational setup cost but is weaker for multi-process concurrency and high write volume.
- Removing Docker improves ease of local running but removes production-like infrastructure simulation.
- UI increases manual testability but must not bypass API validation or auth.

Change plan:

1. Add JSON store with atomic writes.
2. Replace SQLAlchemy entities with serializable dataclasses.
3. Refactor repositories to JSON.
4. Remove Docker/PostgreSQL files and dependencies.
5. Add `/ui` static page.
6. Update tests and docs.
7. Rerun quality gates.

Tests added or changed:

- Test fixtures now use a temporary JSON data file.
- Expiration test updates JSON directly.
- UI availability test added.
- Existing API/security/reliability tests retained.

Validation performed:

- `python -m pytest`: 52 passed.
- `python -m ruff check .`: all checks passed.
- `python -m coverage report -m`: 93% total coverage.

AI assistance used:

- AI proposed using JSON instead of CSV due to nested analytics and metadata.
- AI drafted refactor steps and UI structure.
- Engineer reviewed and adjusted implementation to keep API behavior stable.

Human sign-off rationale:

- The change matches the user's revised requirements, keeps validation coverage, and preserves the original service behavior while making the app easier to run.

## Ambiguous Requirement Scenario

Ambiguous statement: "Use CSV or JSON."

Possible interpretations:

- Store links in CSV and analytics in another CSV.
- Store all data in one JSON file.
- Store each record as separate JSON files.

Chosen interpretation:

- Store all app data in one JSON file at `DATA_FILE`.

Assumptions:

- Human inspectability and easy local running matter more than high-concurrency writes.
- Nested fields such as tags and analytics are first-class, so JSON is cleaner than CSV.

Acceptance criteria:

- App starts without external database installation.
- Data persists across restarts.
- Tests use temporary JSON files.
- Existing API behavior remains stable.

Implementation decision:

- `JSONFileStore` creates the file on startup.
- Writes use a process lock and atomic replace.
- Repositories enforce alias uniqueness and append click events.

Limitations:

- JSON storage is not suitable for multiple app processes writing the same file.
- There are no query indexes.
- Large analytics volume will require a real database or log pipeline later.

Validation:

- Existing API tests pass against JSON storage.
- UI route is tested.
- Lint passes.

## Major Task Trace

| Task name | Prompt intent | Context given to AI | AI output summary | Accepted | Edited | Rejected | Engineer rationale | Validation | Sign-off |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Requirement analysis | Convert assignment into engineering scope | Full assignment and revised user request | Problem, scope, assumptions, criteria | Scope and criteria | Swapped DB/container assumptions | Perfect-production language | Clear review target | Docs review | Signed off |
| Architecture design | Select stack and modules | Need normal app plus JSON | FastAPI/JSON design | Stack and module boundaries | Kept abstractions lean | Extra worker process | Prototype should remain runnable | Code layout | Signed off |
| Storage refactor | Replace external DB | Existing SQL-backed app | JSON store/repositories | Atomic file store | Added process lock | CSV storage | JSON fits nested data | Tests | Signed off |
| URL validation | Draft security checks | Assignment security list | Parser-based validator cases | Most rejection classes | Added IDNA normalization and credential rejection | DNS lookups in request path | Avoid network side effects | Validator/API tests | Signed off |
| Create API | Implement creation flow | Schema and validator context | POST route and service logic | Route behavior | Moved logic to service | Logic in route handler | Maintainability | Integration tests | Signed off |
| Redirect API | Implement lookup and analytics | Expiration/disable needs | Redirect route | 302 and 410 behavior | Added analytics catch wrapper | Blocking analytics | Reliability | Redirect tests | Signed off |
| Browser UI | Add manual testing surface | Need UI plus Swagger | Static HTML test UI | Forms and result panel | Added security quick checks | Separate frontend app | Keep easy local run | UI test | Signed off |
| Tests | Generate coverage | Edge cases list | Unit/integration/security cases | Test categories | Added JSON fixture and UI test | Brittle stress tests | Reliable local suite | 44 passing | Signed off |
| Security review | Check assignment controls | Code and tests | Risks and gaps | Risk list | Added JSON limitations | "100% secure" claim | Honest production framing | Docs | Signed off |
| Documentation | Produce deliverables | Implemented artifacts | README/architecture/log/summary | Structure | Reconciled with actual commands | Placeholder TODOs | Reviewable handoff | Manual review | Signed off |
