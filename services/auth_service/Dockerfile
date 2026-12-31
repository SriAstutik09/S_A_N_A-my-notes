FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN adduser --disabled-password --gecos "" appuser

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .
RUN SECRET_KEY_BUILD=build-only INTERNAL_JWT_SECRET=build-only python manage.py collectstatic --noinput && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8001

CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn auth_project.wsgi:application --bind 0.0.0.0:8001 --workers 2 --timeout 30"]
