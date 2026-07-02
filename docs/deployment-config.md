# Deployment Configuration

The app supports a ConfigMap plus Secret style setup.

Use YAML for non-secret settings:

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

storage:
  json:
    enabled: true
    file: ./data/url_shortener.json
  mysql:
    enabled: false
```

Use environment variables or platform Secrets for secret values:

```text
API_KEYS=<comma-separated-random-api-keys>
IP_HASH_SECRET=<long-random-secret>
STORAGE_MYSQL_PASSWORD=<database-password>
```

At runtime, set:

```text
APP_CONFIG_PATH=/app/config/storage.yaml
STORAGE_CONFIG_PATH=/app/config/storage.yaml
```

Environment variables override YAML values. This lets a deployment pipeline keep
safe defaults in the repo while injecting production credentials from a secure
secret store.

Container startup:

```sh
docker compose up --build
```

Optional MySQL-backed local stack:

```sh
docker compose --profile mysql up --build app-mysql
```

Storage-specific environment overrides are also supported:

```text
STORAGE_JSON_FILE=/app/data/url_shortener.json
STORAGE_MYSQL_ENABLED=true
STORAGE_MYSQL_HOST=mysql
STORAGE_MYSQL_PORT=3306
STORAGE_MYSQL_DATABASE=url_shortener
STORAGE_MYSQL_USER=app_user
STORAGE_MYSQL_PASSWORD=<database-password>
STORAGE_MYSQL_CONNECT_TIMEOUT=10
```
