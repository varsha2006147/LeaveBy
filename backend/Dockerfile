# One image, used by the api now and by the Celery worker/beat in stage 3.

# slim = Debian with the bare minimum; much smaller than the full python image.
FROM python:3.12-slim

# Don't write .pyc files; print logs immediately instead of buffering them.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy ONLY requirements first, then install.
# Docker caches each step (layer). If you change app code but not
# requirements.txt, this expensive install step is reused from cache.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the code. Changes here only rebuild from this line down.
COPY . .

# Run as a non-root user: if the app is ever compromised, the attacker
# isn't root inside the container.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Apply any pending migrations, then start the server.
# 0.0.0.0 = listen on all interfaces; 127.0.0.1 would be unreachable from outside the container.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
