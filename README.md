# AI-Assisted Software Engineering System - URL Shortener

This is a secure URL shortener prototype that runs as a normal FastAPI application. It supports two storage backends selected from `storage.yaml`: MySQL when a complete enabled database configuration is present, or JSON file storage as the default fallback. Swagger/OpenAPI and a built-in browser UI are included for testing.

FastAPI was chosen because it keeps the service compact, reviewable, and easy to run locally or in a container. JSON storage was chosen instead of CSV because the app stores nested link metadata, tags, and click analytics.

## Features

- Create short URLs with generated codes or custom aliases.
- Strict destination URL validation for unsafe schemes, protocol-relative URLs, credentials, control characters, malformed encodings, localhost, and private IPs.
- Redirect with 302 responses and failure-tolerant analytics recording.
- Analytics with totals, day/hour buckets, recent clicks, referrer summary, and user-agent summary.
- API-key protected management and analytics endpoints.
- Expiration, disable, and soft delete support.
- Request IDs, request-size checks, structured errors, health/readiness APIs.
- Browser UI at `/ui`.
- Swagger UI at `/docs`.

## Software Requirements

For the most platform-independent setup, install:

- Docker Desktop or another Docker Engine with Docker Compose.
- Microsoft Edge, Google Chrome, or another modern browser.

For direct local development without Docker, install:

- Windows, macOS, or Linux.
- Python 3.11 or later.
- Command Prompt, PowerShell, Terminal, or Git Bash.
- Git, if you want to clone, commit, or push the project.

Required Python packages are installed from `requirements.txt`:

- FastAPI: web application framework.
- Uvicorn: local application server.
- Pydantic Settings: environment and YAML-backed configuration support.
- PyYAML: reads `storage.yaml`.
- PyMySQL: connects to MySQL when MySQL storage is enabled.
- cryptography: required by MySQL 8 authentication.
- pytest, httpx, ruff, coverage: testing, API test client, linting, and coverage tools.

Optional software for direct local development:

- MySQL Server 8.x: required only if using MySQL storage.
- MySQL Workbench: optional UI tool for viewing MySQL databases and tables.

Docker is now the recommended cross-platform runner. The app can still run
directly from the host machine when you prefer that workflow.

## Install

Docker option:

```sh
docker compose up --build
```

Open:

- Test UI: http://localhost:8000/ui
- Swagger: http://localhost:8000/docs
- Health: http://localhost:8000/health

This uses JSON file storage persisted in a Docker volume. To run the Docker
stack with MySQL instead:

```sh
docker compose --profile mysql up --build app-mysql
```

Direct Python option:

```sh
cd URL-Shortener
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows Command Prompt, use `copy .env.example .env` instead of `cp`.

Edit `storage.yaml` for ConfigMap-style application settings. Environment variables
override YAML and are the preferred way to supply Secret values in production.

- `APP_CONFIG_PATH`: application YAML path. Default: `./storage.yaml`
- `STORAGE_CONFIG_PATH`: storage YAML path. Defaults to `APP_CONFIG_PATH`
- `BASE_URL`: public base URL used in create responses.
- `PORT` / `APP_HOST`: runner bind settings.
- `API_KEYS`: comma-separated API keys. Use a Secret in production.
- `IP_HASH_SECRET`: analytics IP hashing secret. Use a Secret in production.
- `STORAGE_JSON_FILE`: optional JSON storage path override.
- `STORAGE_MYSQL_ENABLED`, `STORAGE_MYSQL_HOST`, `STORAGE_MYSQL_PORT`,
  `STORAGE_MYSQL_DATABASE`, `STORAGE_MYSQL_USER`,
  `STORAGE_MYSQL_PASSWORD`, `STORAGE_MYSQL_CONNECT_TIMEOUT`: optional MySQL
  storage overrides, useful for Docker and deployment platforms.

Example production override:

```sh
export APP_CONFIG_PATH=/app/config/storage.yaml
export API_KEYS=replace-with-long-random-key
export IP_HASH_SECRET=replace-with-long-random-secret
export BASE_URL=https://short.example.com
```

## Run Directly

For step-by-step usage, see [user-guide.md](docs/user-guide.md).

One-click Windows option:

```cmd
run_app.bat
```

Or double-click [run_app.bat](run_app.bat). It installs dependencies, stops anything already listening on port `8000`, starts the service, and opens the UI.

macOS/Linux option:

```sh
./run_app.sh
```

If MySQL is enabled but the hostname, username, password, or server availability is wrong, the runner will ask:

```text
Proceed with JSON storage instead? [Y,N]?
```

Choose `Y` to launch with JSON storage, or `N` to stop, update `storage.yaml`, and rerun the bat file.

Manual option:

```sh
cd URL-Shortener
export DATA_FILE=./data/url_shortener.json
export API_KEYS=dev-local-key
export BASE_URL=http://localhost:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open:

- Test UI: http://127.0.0.1:8000/ui
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health
- Readiness: http://127.0.0.1:8000/ready

If port `8000` is already busy, use `8001` and set `BASE_URL=http://localhost:8001`.

## Run Tests And Quality Gates

```cmd
python -m pytest
python -m ruff check .
```

Current validation result:

- `python -m pytest`: 73 passed.
- `python -m ruff check .`: all checks passed.
- `python -m coverage report -m`: 93% total coverage.

Python 3.14 currently emits dependency warnings from FastAPI/Starlette/Pydantic internals. They do not fail the test suite.

## API Examples

Create:

```cmd
curl -X POST http://localhost:8000/api/v1/urls ^
  -H "Content-Type: application/json" ^
  -d "{\"longUrl\":\"https://example.com/docs?utm=demo\",\"customAlias\":\"docs_demo\",\"title\":\"Docs Demo\",\"tags\":[\"demo\"]}"
```

Redirect:

```cmd
curl -i http://localhost:8000/docs_demo
```

Get metadata:

```cmd
curl http://localhost:8000/api/v1/urls/docs_demo -H "X-API-Key: dev-local-key"
```

Get analytics:

```cmd
curl http://localhost:8000/api/v1/urls/docs_demo/analytics -H "X-API-Key: dev-local-key"
```

Disable:

```cmd
curl -X PATCH http://localhost:8000/api/v1/urls/docs_demo ^
  -H "Content-Type: application/json" ^
  -H "X-API-Key: dev-local-key" ^
  -d "{\"disabled\":true}"
```

Delete:

```cmd
curl -X DELETE http://localhost:8000/api/v1/urls/docs_demo -H "X-API-Key: dev-local-key"
```

## Storage Configuration

Storage is selected from [storage.yaml](storage.yaml).

The same YAML can also carry non-secret application configuration:

```yaml
app:
  name: AI-Assisted URL Shortener
  env: prod
  base_url: https://short.example.com

server:
  host: 0.0.0.0
  port: 8000

security:
  cors_allowed_origins:
    - https://app.example.com
  max_request_bytes: 8192

validation:
  url_max_length: 2048
  alias_min_length: 3
  alias_max_length: 64
  code_length: 7
  code_retry_limit: 8

rate_limits:
  create_per_minute: 30
  analytics_per_minute: 60
  redirect_per_minute: 120

ui:
  default_long_url: https://example.com/docs?source=ui
```

Keep `API_KEYS` and `IP_HASH_SECRET` in a Secret or environment variables for production.
See [deployment-config.md](docs/deployment-config.md)
for a ConfigMap and Secret example.

Default JSON mode:

```yaml
storage:
  json:
    enabled: true
    file: ./data/url_shortener.json
  mysql:
    enabled: false
```

MySQL mode:

```yaml
storage:
  json:
    enabled: true
    file: ./data/url_shortener.json
  mysql:
    enabled: true
    host: localhost
    port: 3306
    database: url_shortener
    user: app_user
    password: app_password
    connect_timeout: 5
```

Selection behavior:

- If `mysql.enabled` is `true` and `host`, `database`, `user`, and `password` are present, MySQL is used.
- If MySQL is disabled, missing, or incomplete, JSON storage is used.
- If MySQL config is complete but connection fails, such as wrong hostname or wrong credentials, the app logs a warning and uses JSON storage.
- When MySQL is enabled, the app creates the configured database automatically if it does not exist.
- The MySQL tables are also created automatically if they do not exist.
- JSON storage creates the configured file automatically.

The JSON file stores:

- `urls`: short URL records keyed by short code.
- `clicks`: analytics events.
- `next_click_id`: counter for click event IDs.

Writes are protected by a process lock and saved atomically with a temporary file plus replace operation.

## Known Limitations

- JSON file storage is suitable for local demos and fallback behavior, not high-concurrency production traffic.
- MySQL schema is auto-created for prototype convenience; production should use migrations.
- In-memory rate limiting is per process and resets on restart.
- The app blocks literal private/internal targets but does not resolve public hostnames to detect DNS rebinding.
- Analytics writes are failure-tolerant but not queued durably.
- API-key auth is intentionally simple; production should add scoped auth, rotation, and audit trails.
