#!/usr/bin/env python3
"""
Skrip Restore Database untuk My Notes (SQLite Lokal & MySQL Docker).

Penggunaan:
  python deploy/restore_db.py backups/mynotes_sqlite_20261231_133000.tar.gz --mode sqlite --yes
  python deploy/restore_db.py backups/mynotes_docker_20261231_133000.tar.gz --mode docker --yes
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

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


def safe_extract(tar: tarfile.TarFile, target_dir: Path) -> None:
    target_resolved = target_dir.resolve()
    for member in tar.getmembers():
        dest = (target_dir / member.name).resolve()
        if not str(dest).startswith(str(target_resolved)):
            raise RuntimeError(f"Path tidak aman di dalam arsip: {member.name}")
    tar.extractall(path=target_dir, filter="data")


def restore_sqlite(extracted_dir: Path) -> None:
    for db_name, target_path in SERVICES_SQLITE.items():
        backup_file = extracted_dir / f"{db_name}.sqlite3"
        if not backup_file.exists():
            print(f"[SKIP] {db_name}.sqlite3 tidak ada di dalam arsip backup.")
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        src_conn = sqlite3.connect(str(backup_file))
        dst_conn = sqlite3.connect(str(target_path))
        with dst_conn:
            src_conn.backup(dst_conn)
        dst_conn.close()
        src_conn.close()
        print(f"[OK] Restore SQLite {db_name} -> {target_path}")


def restore_docker_mysql(extracted_dir: Path, env_vars: dict[str, str]) -> None:
    root_pw = os.environ.get("MYSQL_ROOT_PASSWORD") or env_vars.get("MYSQL_ROOT_PASSWORD", "")
    if not root_pw:
        raise RuntimeError("MYSQL_ROOT_PASSWORD tidak ditemukan di environment maupun .env")

    for db_name in MYSQL_DBS:
        sql_file = extracted_dir / f"{db_name}.sql"
        if not sql_file.exists():
            print(f"[SKIP] {db_name}.sql tidak ada di dalam arsip backup.")
            continue
        sql_bytes = sql_file.read_bytes()
        cmd = [
            "docker",
            "compose",
            "exec",
            "-T",
            "-e",
            f"MYSQL_PWD={root_pw}",
            "mysql",
            "mysql",
            "-u",
            "root",
            "--default-character-set=utf8mb4",
            db_name,
        ]
        result = subprocess.run(
            cmd,
            cwd=str(BASE_DIR),
            input=sql_bytes,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"Gagal restore MySQL {db_name}: {stderr}")
        print(f"[OK] Restore MySQL {db_name} selesai.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore database My Notes dari arsip .tar.gz.")
    parser.add_argument("archive", help="Path ke file backup .tar.gz")
    parser.add_argument(
        "--mode",
        choices=["sqlite", "docker"],
        default="sqlite",
        help="Mode restore: 'sqlite' untuk lokal atau 'docker' untuk MySQL Docker Compose.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Lewati konfirmasi interaktif.",
    )
    args = parser.parse_args()

    archive_path = Path(args.archive).resolve()
    if not archive_path.exists():
        print(f"[ERROR] File arsip tidak ditemukan: {archive_path}", file=sys.stderr)
        return 1

    if not args.yes:
        answer = input(
            f"PERINGATAN: Data saat ini akan ditimpa dengan isi '{archive_path.name}'. Lanjutkan? [y/N]: "
        ).strip().lower()
        if answer not in ("y", "yes", "ya"):
            print("Restore dibatalkan.")
            return 0

    env_vars = load_dotenv(BASE_DIR / ".env")
    tmp_dir = Path(tempfile.mkdtemp(prefix="mynotes_restore_"))
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            safe_extract(tar, tmp_dir)

        if args.mode == "sqlite":
            restore_sqlite(tmp_dir)
        else:
            restore_docker_mysql(tmp_dir, env_vars)

        print("\n[SELESAI] Restore seluruh database berhasil.")
        return 0
    except Exception as exc:
        print(f"[ERROR] Restore gagal: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
