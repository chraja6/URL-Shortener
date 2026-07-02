FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_CONFIG_PATH=/app/config/storage.yaml \
    STORAGE_CONFIG_PATH=/app/config/storage.yaml \
    DATA_FILE=/app/data/url_shortener.json \
    FORCE_JSON_STORAGE=true \
    BASE_URL=http://localhost:8000 \
    APP_HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY storage.yaml ./storage.yaml

RUN mkdir -p /app/data /app/config \
    && cp /app/storage.yaml /app/config/storage.yaml \
    && chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
