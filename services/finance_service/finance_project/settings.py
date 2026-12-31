from __future__ import annotations

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def load_root_dotenv() -> None:
    env_file = BASE_DIR.parent.parent / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_root_dotenv()


def env_bool(name: str, default: bool = False) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = (
    os.environ.get("FINANCE_SECRET_KEY")
    or os.environ.get("SECRET_KEY_BUILD")
    or ("dev-insecure-finance-key-local-only" if DEBUG else "")
)
if not SECRET_KEY:
    raise RuntimeError("FINANCE_SECRET_KEY wajib diatur di environment (.env) saat DJANGO_DEBUG=False.")

INTERNAL_JWT_SECRET = os.environ.get("INTERNAL_JWT_SECRET") or (
    "dev-insecure-internal-jwt-secret-local-only-64chars-minimum-123456" if DEBUG else ""
)
if not INTERNAL_JWT_SECRET:
    raise RuntimeError("INTERNAL_JWT_SECRET wajib diatur di environment (.env).")

SERVICE_NAME = "finance_service"

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,finance_service,testserver").split(",")
    if h.strip()
]
if "testserver" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("testserver")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "rest_framework",
    "ledger",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "finance_project.urls"
WSGI_APPLICATION = "finance_project.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

default_sqlite = f"sqlite:///{(BASE_DIR / 'finance_db.sqlite3').as_posix()}"
db_url = os.environ.get("DATABASE_URL") or os.environ.get("FINANCE_DATABASE_URL") or default_sqlite

DATABASES = {
    "default": dj_database_url.parse(
        db_url,
        conn_max_age=60,
        conn_health_checks=True,
    )
}
if DATABASES["default"]["ENGINE"].endswith("mysql"):
    DATABASES["default"].setdefault("OPTIONS", {})
    DATABASES["default"]["OPTIONS"]["charset"] = "utf8mb4"

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "UNAUTHENTICATED_USER": None,
}
