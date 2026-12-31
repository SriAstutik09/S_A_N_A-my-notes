#!/usr/bin/env python3
"""
Launcher Lokal Otomatis untuk My Notes (4 Django Microservices).
Berjalan di Windows, macOS, dan Linux tanpa perlu membuat database manual.

Fitur:
1. Membuat file .env otomatis dengan secret kriptografis acak jika belum ada.
2. Menjalankan `migrate` untuk keempat microservice (4 file SQLite otomatis terbuat).
3. Menyalakan web (8000), auth_service (8001), notes_service (8002), finance_service (8003).
"""
from __future__ import annotations

import argparse
import os
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

SERVICES = [
    {
        "name": "auth_service",
        "dir": BASE_DIR / "services" / "auth_service",
        "port": 8001,
        "db_env_key": "AUTH_DATABASE_URL",
        "default_sqlite": BASE_DIR / "services" / "auth_service" / "auth_db.sqlite3",
    },
    {
        "name": "notes_service",
        "dir": BASE_DIR / "services" / "notes_service",
        "port": 8002,
        "db_env_key": "NOTES_DATABASE_URL",
        "default_sqlite": BASE_DIR / "services" / "notes_service" / "notes_db.sqlite3",
    },
    {
        "name": "finance_service",
        "dir": BASE_DIR / "services" / "finance_service",
        "port": 8003,
        "db_env_key": "FINANCE_DATABASE_URL",
        "default_sqlite": BASE_DIR / "services" / "finance_service" / "finance_db.sqlite3",
    },
    {
        "name": "web",
        "dir": BASE_DIR / "services" / "web",
        "port": 8000,
        "db_env_key": "WEB_DATABASE_URL",
        "default_sqlite": BASE_DIR / "services" / "web" / "web_db.sqlite3",
    },
]


def sqlite_url(path: Path) -> str:
    posix = path.resolve().as_posix()
    if posix.startswith("/"):
        return f"sqlite:////{posix.lstrip('/')}"
    return f"sqlite:///{posix}"


def ensure_env_file() -> None:
    if ENV_FILE.exists():
        print(f"[env] Menggunakan konfigurasi dari {ENV_FILE}")
        return

    print("[env] File .env belum ada — membuat .env otomatis dengan secret acak yang aman...")
    content = "\n".join(
        [
            "# File .env otomatis dibuat oleh run_local.py",
            "DJANGO_DEBUG=True",
            "COOKIE_SECURE=False",
            "DOMAIN_NAME=localhost",
            "ALLOWED_HOSTS=localhost,127.0.0.1,testserver,web,auth_service,notes_service,finance_service",
            "CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000",
            "",
            f"WEB_SECRET_KEY={secrets.token_urlsafe(50)}",
            f"AUTH_SECRET_KEY={secrets.token_urlsafe(50)}",
            f"NOTES_SECRET_KEY={secrets.token_urlsafe(50)}",
            f"FINANCE_SECRET_KEY={secrets.token_urlsafe(50)}",
            f"INTERNAL_JWT_SECRET={secrets.token_urlsafe(64)}",
            "",
            "AUTH_SERVICE_URL=http://127.0.0.1:8001",
            "NOTES_SERVICE_URL=http://127.0.0.1:8002",
            "FINANCE_SERVICE_URL=http://127.0.0.1:8003",
            "INTERNAL_API_TIMEOUT=5",
            "",
            f"WEB_DATABASE_URL={sqlite_url(SERVICES[3]['default_sqlite'])}",
            f"AUTH_DATABASE_URL={sqlite_url(SERVICES[0]['default_sqlite'])}",
            f"NOTES_DATABASE_URL={sqlite_url(SERVICES[1]['default_sqlite'])}",
            f"FINANCE_DATABASE_URL={sqlite_url(SERVICES[2]['default_sqlite'])}",
            "",
            f"MYSQL_ROOT_PASSWORD={secrets.token_urlsafe(24)}",
            f"WEB_DB_PASSWORD={secrets.token_urlsafe(24)}",
            f"AUTH_DB_PASSWORD={secrets.token_urlsafe(24)}",
            f"NOTES_DB_PASSWORD={secrets.token_urlsafe(24)}",
            f"FINANCE_DB_PASSWORD={secrets.token_urlsafe(24)}",
            "",
        ]
    )
    ENV_FILE.write_text(content, encoding="utf-8")
    print(f"[env] File .env berhasil dibuat di {ENV_FILE}")


def parse_env_file() -> dict[str, str]:
    env_map: dict[str, str] = {}
    if not ENV_FILE.exists():
        return env_map
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        env_map[key.strip()] = val.strip().strip('"').strip("'")
    return env_map


def build_service_env(base_env: dict[str, str], svc: dict) -> dict[str, str]:
    env = os.environ.copy()
    for k, v in base_env.items():
        env.setdefault(k, v)
    db_url = env.get(svc["db_env_key"]) or sqlite_url(svc["default_sqlite"])
    env["DATABASE_URL"] = db_url
    env["PYTHONUNBUFFERED"] = "1"
    return env


def run_migrations(base_env: dict[str, str]) -> None:
    print("\n[migrate] Menjalankan migrasi database untuk keempat microservice...")
    for svc in SERVICES:
        svc_env = build_service_env(base_env, svc)
        print(f"  -> Migrasi {svc['name']}...")
        cmd = [sys.executable, "manage.py", "migrate", "--noinput"]
        res = subprocess.run(cmd, cwd=str(svc["dir"]), env=svc_env, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Migrasi gagal pada service {svc['name']}")
    print("[migrate] Seluruh database siap digunakan!\n")


def stream_output(prefix: str, pipe) -> None:
    try:
        for line in iter(pipe.readline, ""):
            if not line:
                break
            sys.stdout.write(f"[{prefix}] {line}")
            sys.stdout.flush()
    except Exception:
        pass


def run_tests(base_env: dict[str, str]) -> int:
    print("\n[test] Menjalankan test otomatis untuk keempat microservice...")
    for svc in SERVICES:
        svc_env = build_service_env(base_env, svc)
        print(f"\n=== Testing {svc['name']} ===")
        cmd = [sys.executable, "manage.py", "test", "--verbosity=2"]
        res = subprocess.run(cmd, cwd=str(svc["dir"]), env=svc_env, check=False)
        if res.returncode != 0:
            print(f"[GAGAL] Test gagal pada {svc['name']}", file=sys.stderr)
            return res.returncode
    print("\n[SUKSES] Semua test pada keempat service lulus!")
    return 0


def start_services(base_env: dict[str, str], host: str) -> int:
    processes: list[subprocess.Popen] = []
    threads: list[threading.Thread] = []

    def shutdown_all(*_args) -> None:
        print("\n[stop] Menghentikan seluruh microservice...")
        for proc in processes:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
        deadline = time.time() + 5
        for proc in processes:
            while proc.poll() is None and time.time() < deadline:
                time.sleep(0.1)
            if proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass

    signal.signal(signal.SIGINT, lambda s, f: (shutdown_all(), sys.exit(0)))
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda s, f: (shutdown_all(), sys.exit(0)))

    try:
        for svc in SERVICES:
            svc_env = build_service_env(base_env, svc)
            bind_addr = f"{host}:{svc['port']}"
            cmd = [sys.executable, "manage.py", "runserver", bind_addr, "--noreload"]
            proc = subprocess.Popen(
                cmd,
                cwd=str(svc["dir"]),
                env=svc_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            processes.append(proc)
            t = threading.Thread(target=stream_output, args=(svc["name"], proc.stdout), daemon=True)
            t.start()
            threads.append(t)

        print("==============================================================")
        print("  MY NOTES BERJALAN!")
        print(f"  Buka aplikasi di browser: http://{host}:8000")
        print("  Internal Services:")
        print(f"    - auth_service    : http://{host}:8001/health/")
        print(f"    - notes_service   : http://{host}:8002/health/")
        print(f"    - finance_service : http://{host}:8003/health/")
        print("  Tekan Ctrl+C untuk menghentikan semua service.")
        print("==============================================================\n")

        while True:
            for svc, proc in zip(SERVICES, processes):
                code = proc.poll()
                if code is not None:
                    print(f"[ERROR] Service {svc['name']} berhenti dengan kode {code}.", file=sys.stderr)
                    shutdown_all()
                    return code or 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        shutdown_all()
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Jalankan My Notes (4 Django Microservices) secara lokal.")
    parser.add_argument("--migrate-only", action="store_true", help="Hanya buat .env dan jalankan migrasi.")
    parser.add_argument("--test", action="store_true", help="Jalankan seluruh test di keempat service.")
    parser.add_argument("--host", default="127.0.0.1", help="Host bind address (default: 127.0.0.1).")
    args = parser.parse_args()

    ensure_env_file()
    base_env = parse_env_file()
    run_migrations(base_env)

    if args.migrate_only:
        return 0
    if args.test:
        return run_tests(base_env)
    return start_services(base_env, args.host)


if __name__ == "__main__":
    raise SystemExit(main())
