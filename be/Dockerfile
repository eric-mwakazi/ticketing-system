FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    LOCAL_UPLOAD_DIR=/data/uploads

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as a non-root user. /data holds local uploads when S3 is not used.
RUN useradd --system --uid 10001 appuser \
    && mkdir -p /data/uploads \
    && chown -R appuser /data /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/healthz' % os.environ['APP_PORT'], timeout=3)"

# uvicorn directly: run.py enables auto-reload, which is for development.
CMD ["sh", "-c", "exec uvicorn app.main:app --host \"$APP_HOST\" --port \"$APP_PORT\""]
