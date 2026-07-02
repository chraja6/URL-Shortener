# URL Shortener User Guide

## Overview

- This application creates short URLs from long website links.
- It provides:
  - A browser testing UI.
  - Swagger API documentation.
  - JSON or MySQL storage.
  - Link analytics.
  - Link enable, disable, update, and delete actions.

## Start The Application

- Open a terminal.
- Go to the application folder.
- Recommended cross-platform option:

```sh
docker compose up --build
```

- Windows direct-run option:

```cmd
run_app.bat
```

- macOS/Linux direct-run option:

```sh
./run_app.sh
```

- With Docker, open the application manually. With the direct-run scripts, it opens automatically.
- Use:

```text
http://localhost:8000/ui
```

## Main Pages

- Test UI:
  - `http://127.0.0.1:8000/ui`
  - Use this page to test all application functionality.

- Swagger:
  - `http://127.0.0.1:8000/docs`
  - Use this page to test APIs directly.

- Health check:
  - `http://127.0.0.1:8000/health`
  - Shows whether the service is running.

## Create A Short URL

- Enter the original website link in `Long URL`.
- Optionally enter a custom short name in `Custom alias`.
- Optionally select an expiry date in `Expires at`.
- Optionally enter `Title`.
- Optionally enter comma-separated `Tags`.
- Click `Create`.

Expected result:

- The short URL appears under the Create form.
- The generated short code is copied into the `Short code` field.
- The API response appears in the `Result` area.

## Custom Alias Rules

- Allowed:
  - Letters.
  - Numbers.
  - Dash `-`.
  - Underscore `_`.

- Not allowed:
  - Spaces.
  - Slash `/`.
  - Dot `.`.
  - Special characters.
  - Reserved words such as `login`, `admin`, `api`, `docs`.

- If an alias is already used, the form shows a suggestion.

## Open A Short URL

- Enter the short code in `Short code`.
- Click `Open redirect`.

Expected result:

- If the short URL is active, it opens the original website.
- If the short URL is disabled, the page shows a message.
- If the short URL does not exist, the page shows a message.

## Get Metadata

- Enter the API key.
- Enter the short code.
- Click `Get metadata`.

Expected result:

- The `Result` area shows:
  - Short code.
  - Short URL.
  - Original URL.
  - Title.
  - Tags.
  - Expiry.
  - Disabled status.
  - Created and updated timestamps.

## Get Analytics

- Enter the API key.
- Enter the short code.
- Click `Get analytics`.

Expected result:

- The `Result` area shows:
  - Total clicks.
  - Clicks by day.
  - Clicks by hour.
  - Referrer summary.
  - User agent summary.
  - Recent clicks.

## Disable A Link

- Enter the API key.
- Enter the short code.
- Click `Disable`.

Expected result:

- A message appears under the Disable button area.
- The short URL no longer redirects.
- Opening it returns a `Short URL is no longer available` message.

## Enable A Link

- Enter the API key.
- Enter the short code.
- Click `Enable / update`.

Expected result:

- A message appears under the Enable / update button area.
- The short URL starts redirecting again.

## Update A Link

- Enter the API key.
- Enter the short code.
- Optionally select `New expiration`.
- Optionally enter `New title`.
- Click `Enable / update`.

Expected result:

- A message appears under the Enable / update button area.
- The link metadata is updated.

## Delete A Link

- Enter the API key.
- Enter the short code.
- Click `Delete`.

Expected result:

- A message appears under the Delete button area.
- The short URL is removed from storage.
- For JSON storage, the entry is removed from the JSON file.

## Quick Security Check

- This section tests unsafe URLs.
- Click these buttons only when you want to test security validation.

Buttons:

- `javascript:`
  - Tests `javascript:alert(1)`.
  - Expected result: blocked.

- `localhost`
  - Tests `http://localhost`.
  - Expected result: blocked.

- `protocol-relative`
  - Tests `//evil.example`.
  - Expected result: blocked.

Important:

- These buttons replace the `Long URL` field with unsafe test values.
- Do not click them when creating a normal short URL.

## Valid URL Examples

- `https://www.booking.com/index.html`
- `https://www.google.com/search?q=test`
- `https://example.com/docs?source=ui`

## Invalid URL Examples

- `javascript:alert(1)`
- `data:text/html,<script>alert(1)</script>`
- `file:///C:/Windows`
- `//evil.example`
- `http://localhost`
- `http://127.0.0.1`

## Storage Options

- JSON storage:
  - Default fallback storage.
  - Stores data in `data/url_shortener.json`.
  - Good for local testing.

- MySQL storage:
  - Used when valid MySQL details are configured in `storage.yaml`.
  - The application creates the database and tables if missing.

## MySQL Configuration

- Open `storage.yaml`.
- Update:

```yaml
storage:
  mysql:
    enabled: true
    host: localhost
    port: 3306
    database: url_shortener
    user: your_username
    password: your_password
    connect_timeout: 5
```

- If MySQL details are missing or incorrect, the runner asks whether to continue with JSON storage.

## API Key

- Management actions require an API key:
  - Get metadata.
  - Get analytics.
  - Enable / update.
  - Disable.
  - Delete.

- For local testing, the default key is configured in `storage.yaml`.
- In local mode, the UI can read the API key from `storage.yaml` and display it as a masked password field.
- The masked value is still used automatically when you click metadata, analytics, update, disable, or delete.
- In production, configure `API_KEYS` through an environment variable or Secret.
- In production mode, the UI does not expose the API key.

## Common Issues

- Port already in use:
  - `run_app.bat` tries to stop the old process automatically.

- Browser still shows old behavior:
  - Press `Ctrl + F5`.

- MySQL connection fails:
  - Check host, port, username, password, and whether MySQL is running.
  - Choose JSON fallback if you want to continue without MySQL.

- Short URL says unavailable after disable:
  - Click `Enable / update`.
  - Then use `Open redirect` again.

- JSON file looks empty:
  - This is normal after clearing storage.
  - New links are added after clicking `Create`.

## Production Notes

- Do not use local default secrets in production.
- Configure secrets using environment variables or platform Secrets:

```text
API_KEYS=<secure-api-key>
IP_HASH_SECRET=<secure-random-secret>
```

- Configure non-secret values in YAML:
  - Base URL.
  - Port.
  - Rate limits.
  - Validation limits.
  - Storage settings.

- When `APP_ENV=prod`, the app rejects local default secrets.
