# ==============================================================================
# Dockerfile All-in-One untuk Hosting Gratis (Render.com / Hugging Face Spaces / Koyeb)
# Menjalankan keempat Django Microservices di dalam 1 container gratis.
# (Untuk deployment VPS multi-container MySQL + Caddy, gunakan docker-compose.yml)
# ==============================================================================
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    DATA_DIR=/app/data

WORKDIR /app

RUN adduser --disabled-password --gecos "" --uid 1000 appuser

COPY services/web/requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

COPY . /app

RUN mkdir -p /app/data && \
    SECRET_KEY_BUILD=build-only INTERNAL_JWT_SECRET=build-only python services/web/manage.py collectstatic --noinput && \
    SECRET_KEY_BUILD=build-only INTERNAL_JWT_SECRET=build-only python services/auth_service/manage.py collectstatic --noinput && \
    SECRET_KEY_BUILD=build-only INTERNAL_JWT_SECRET=build-only python services/notes_service/manage.py collectstatic --noinput && \
    SECRET_KEY_BUILD=build-only INTERNAL_JWT_SECRET=build-only python services/finance_service/manage.py collectstatic --noinput && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

CMD ["python", "deploy/start_free_cloud.py"]
