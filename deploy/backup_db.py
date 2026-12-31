#!/usr/bin/env python3
"""
Skrip Backup Database Otomatis untuk My Notes (SQLite Lokal & MySQL Docker).

Penggunaan:
  python deploy/backup_db.py                 # Deteksi otomatis (SQLite lokal)
  python deploy/backup_db.py --mode sqlite   # Backup 4 file SQLite lokal
  python deploy/backup_db.py --mode docker   # Backup 4 database MySQL di Docker
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_ROOT = BASE_DIR / "backups"

SERVICES_SQLITE = {
    "web_db": BASE_DIR / "services" / "web" / "web_db.sqlite3",
    "auth_db": BASE_DIR / "services" / "auth_service" / "auth_db.sqlite3",
    "notes_db": BASE_DIR / "services" / "notes_service" / "notes_db.sqlite3",
    "finance_db": BASE_DIR / "services" / "finance_service" / "finance_db.sqlite3",
}

MYSQL_DBS = ["web_db", "auth_db", "notes_db", "finance_db"]


def load_dotenv(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def backup_sqlite(dest_dir: Path) -> list[Path]:
    saved: list[Path] = []
    for db_name, src_path in SERVICES_SQLITE.items():
        if not src_path.exists():
            print(f"[SKIP] {db_name}: file belum ada ({src_path})")
            continue
        out_file = dest_dir / f"{db_name}.sqlite3"
        # Gunakan SQLite Online Backup API agar aman walau aplikasi sedang jalan
        src_conn = sqlite3.connect(str(src_path))
        dst_conn = sqlite3.connect(str(out_file))
        with dst_conn:
            src_conn.backup(dst_conn)
        dst_conn.close()
        src_conn.close()
        saved.append(out_file)
        print(f"[OK] Backup SQLite {db_name} -> {out_file}")
    return saved


def backup_docker_mysql(dest_dir: Path, env_vars: dict[str, str]) -> list[Path]:
    root_pw = os.environ.get("MYSQL_ROOT_PASSWORD") or env_vars.get("MYSQL_ROOT_PASSWORD", "")
    if not root_pw:
        raise RuntimeError("MYSQL_ROOT_PASSWORD tidak ditemukan di environment maupun .env")

    saved: list[Path] = []
    for db_name in MYSQL_DBS:
        out_file = dest_dir / f"{db_name}.sql"
        cmd = [
            "docker",
            "compose",
            "exec",
            "-T",
            "-e",
            f"MYSQL_PWD={root_pw}",
            "mysql",
            "mysqldump",
            "-u",
            "root",
            "--single-transaction",
            "--routines",
            "--triggers",
            "--default-character-set=utf8mb4",
            db_name,
        ]
        result = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, check=False)
        if result.returncode != 0:
            stderr = result.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"Gagal mysqldump {db_name}: {stderr}")
        out_file.write_bytes(result.stdout)
        saved.append(out_file)
        print(f"[OK] Backup MySQL {db_name} -> {out_file}")
    return saved


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup seluruh database My Notes.")
    parser.add_argument(
        "--mode",
        choices=["sqlite", "docker"],
        default="sqlite",
        help="Mode backup: 'sqlite' untuk lokal atau 'docker' untuk MySQL Docker Compose.",
    )
    args = parser.parse_args()

    timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    work_dir = BACKUP_ROOT / f"mynotes_{args.mode}_{timestamp}"
    work_dir.mkdir(parents=True, exist_ok=True)

    env_vars = load_dotenv(BASE_DIR / ".env")

    try:
        if args.mode == "sqlite":
            files = backup_sqlite(work_dir)
        else:
            files = backup_docker_mysql(work_dir, env_vars)

        if not files:
            shutil.rmtree(work_dir, ignore_errors=True)
            print("[INFO] Tidak ada database yang di-backup.")
            return 1

        archive_path = BACKUP_ROOT / f"mynotes_{args.mode}_{timestamp}.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tar:
            for f in files:
                tar.add(f, arcname=f.name)
        shutil.rmtree(work_dir, ignore_errors=True)
        print(f"\n[SELESAI] Arsip backup tersimpan di: {archive_path}")
        return 0
    except Exception as exc:
        shutil.rmtree(work_dir, ignore_errors=True)
        print(f"[ERROR] Backup gagal: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
