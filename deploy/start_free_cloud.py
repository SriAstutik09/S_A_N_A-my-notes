#!/usr/bin/env python3
"""
Launcher Produksi Satu-Container (Free Tier Cloud seperti Render.com, Koyeb, atau Hugging Face Spaces).
Menjalankan keempat microservice Django secara terisolasi di dalam satu container gratis:
- auth_service    -> internal 127.0.0.1:8001
- notes_service   -> internal 127.0.0.1:8002
- finance_service -> internal 127.0.0.1:8003
- web (gateway)   -> publik   0.0.0.0:$PORT (default 8000 / 7860 / 10000)
"""
from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

PUBLIC_PORT = os.environ.get("PORT", "8000")

SHARED_JWT_SECRET = os.environ.get("INTERNAL_JWT_SECRET") or secrets.token_urlsafe(64)

SERVICES = [
    {
        "name": "auth_service",
        "dir": BASE_DIR / "services" / "auth_service",
        "wsgi": "auth_project.wsgi:application",
        "bind": "127.0.0.1:8001",
        "workers": "1",
        "secret_env": "AUTH_SECRET_KEY",
        "db_env": "AUTH_DATABASE_URL",
        "sqlite_file": DATA_DIR / "auth_db.sqlite3",
    },
    {
        "name": "notes_service",
        "dir": BASE_DIR / "services" / "notes_service",
        "wsgi": "notes_project.wsgi:application",
        "bind": "127.0.0.1:8002",
        "workers": "1",
        "secret_env": "NOTES_SECRET_KEY",
        "db_env": "NOTES_DATABASE_URL",
        "sqlite_file": DATA_DIR / "notes_db.sqlite3",
    },
    {
        "name": "finance_service",
        "dir": BASE_DIR / "services" / "finance_service",
        "wsgi": "finance_project.wsgi:application",
        "bind": "127.0.0.1:8003",
        "workers": "1",
        "secret_env": "FINANCE_SECRET_KEY",
        "db_env": "FINANCE_DATABASE_URL",
        "sqlite_file": DATA_DIR / "finance_db.sqlite3",
    },
    {
        "name": "web",
        "dir": BASE_DIR / "services" / "web",
        "wsgi": "web_project.wsgi:application",
        "bind": f"0.0.0.0:{PUBLIC_PORT}",
        "workers": "2",
        "secret_env": "WEB_SECRET_KEY",
        "db_env": "WEB_DATABASE_URL",
        "sqlite_file": DATA_DIR / "web_db.sqlite3",
    },
]


def sqlite_url(path: Path) -> str:
    posix = path.resolve().as_posix()
    if posix.startswith("/"):
        return f"sqlite:////{posix.lstrip('/')}"
    return f"sqlite:///{posix}"


def build_env(svc: dict) -> dict[str, str]:
    env = os.environ.copy()
    env["DJANGO_DEBUG"] = env.get("DJANGO_DEBUG", "False")
    env["COOKIE_SECURE"] = env.get("COOKIE_SECURE", "True")
    env["INTERNAL_JWT_SECRET"] = SHARED_JWT_SECRET
    env.setdefault(svc["secret_env"], secrets.token_urlsafe(50))

    # Izinkan domain otomatis dari Render, Koyeb, Railway, Hugging Face Spaces
    allowed = env.get("ALLOWED_HOSTS", "*")
    env["ALLOWED_HOSTS"] = allowed

    render_url = env.get("RENDER_EXTERNAL_URL", "")
    space_host = env.get("SPACE_HOST", "")
    trusted = [
        o.strip()
        for o in env.get("CSRF_TRUSTED_ORIGINS", "https://*.onrender.com,https://*.hf.space,https://*.koyeb.app").split(",")
        if o.strip()
    ]
    if render_url and render_url not in trusted:
        trusted.append(render_url)
    if space_host and f"https://{space_host}" not in trusted:
        trusted.append(f"https://{space_host}")
    env["CSRF_TRUSTED_ORIGINS"] = ",".join(trusted)

    env["AUTH_SERVICE_URL"] = "http://127.0.0.1:8001"
    env["NOTES_SERVICE_URL"] = "http://127.0.0.1:8002"
    env["FINANCE_SERVICE_URL"] = "http://127.0.0.1:8003"

    db_url = env.get(svc["db_env"]) or env.get("CLOUD_DATABASE_URL") or sqlite_url(svc["sqlite_file"])
    env["DATABASE_URL"] = db_url
    return env


def main() -> int:
    print("[cloud-boot] Menjalankan migrasi untuk keempat microservice...")
    for svc in SERVICES:
        env = build_env(svc)
        res = subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            cwd=str(svc["dir"]),
            env=env,
            check=False,
        )
        if res.returncode != 0:
            print(f"[ERROR] Migrasi gagal pada {svc['name']}", file=sys.stderr)
            return res.returncode

    procs: list[subprocess.Popen] = []

    def stop_all(*_args):
        for p in procs:
            if p.poll() is None:
                p.terminate()
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop_all)
    signal.signal(signal.SIGINT, stop_all)

    for svc in SERVICES:
        env = build_env(svc)
        cmd = [
            "gunicorn",
            svc["wsgi"],
            "--bind",
            svc["bind"],
            "--workers",
            svc["workers"],
            "--timeout",
            "30",
            "--access-logfile",
            "-",
        ]
        print(f"[cloud-boot] Menyalakan {svc['name']} di {svc['bind']}...")
        p = subprocess.Popen(cmd, cwd=str(svc["dir"]), env=env)
        procs.append(p)
        time.sleep(0.5)

    while True:
        for svc, p in zip(SERVICES, procs):
            code = p.poll()
            if code is not None:
                print(f"[ERROR] {svc['name']} berhenti dengan kode {code}", file=sys.stderr)
                stop_all()
        time.sleep(1.0)


if __name__ == "__main__":
    raise SystemExit(main())
