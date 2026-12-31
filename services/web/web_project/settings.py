from __future__ import annotations

import os
from pathlib import Path

import dj_database_url
from django.utils.translation import gettext_lazy as _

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
    os.environ.get("WEB_SECRET_KEY")
    or os.environ.get("SECRET_KEY_BUILD")
    or ("dev-insecure-web-key-local-only" if DEBUG else "")
)
if not SECRET_KEY:
    raise RuntimeError("WEB_SECRET_KEY wajib diatur di environment (.env) saat DJANGO_DEBUG=False.")

INTERNAL_JWT_SECRET = os.environ.get("INTERNAL_JWT_SECRET") or (
    "dev-insecure-internal-jwt-secret-local-only-64chars-minimum-123456" if DEBUG else ""
)
if not INTERNAL_JWT_SECRET:
    raise RuntimeError("INTERNAL_JWT_SECRET wajib diatur di environment (.env).")

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,web,testserver").split(",")
    if h.strip()
]
if "testserver" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("testserver")

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000,https://localhost",
    ).split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "gateway",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "gateway.middleware.DefaultIndonesianLocaleMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "web_project.urls"
WSGI_APPLICATION = "web_project.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.messages.context_processors.messages",
                "gateway.context_processors.ui_preferences",
            ],
        },
    },
]

default_sqlite = f"sqlite:///{(BASE_DIR / 'web_db.sqlite3').as_posix()}"
db_url = os.environ.get("DATABASE_URL") or os.environ.get("WEB_DATABASE_URL") or default_sqlite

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

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = env_bool("COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = env_bool("COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7  # 7 hari
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LANGUAGE_CODE = "id"
LANGUAGES = [
    ("id", _("Bahasa Indonesia")),
    ("en", _("English")),
]
LANGUAGE_COOKIE_NAME = "mynotes_lang"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365
LANGUAGE_COOKIE_SAMESITE = "Lax"
LANGUAGE_COOKIE_SECURE = env_bool("COOKIE_SECURE", not DEBUG)

LOCALE_PATHS = [BASE_DIR / "locale"]

TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)
(BASE_DIR / "static").mkdir(exist_ok=True)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_SERVICE_URL = os.environ.get("AUTH_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
NOTES_SERVICE_URL = os.environ.get("NOTES_SERVICE_URL", "http://127.0.0.1:8002").rstrip("/")
FINANCE_SERVICE_URL = os.environ.get("FINANCE_SERVICE_URL", "http://127.0.0.1:8003").rstrip("/")
INTERNAL_API_TIMEOUT = float(os.environ.get("INTERNAL_API_TIMEOUT", "5"))

OWNER_USERNAMES = {
    u.strip().lower()
    for u in os.environ.get("OWNER_USERNAMES", "nuralami,sriastutik09,s_a_n_a").split(",")
    if u.strip()
}
