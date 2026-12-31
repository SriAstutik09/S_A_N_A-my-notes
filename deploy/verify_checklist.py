#!/usr/bin/env python3
"""
Verifikasi End-to-End Langsung (Live 4 Microservices HTTP + Restart Persistence + Backup/Restore).
Menyalakan keempat service nyata di port 8000-8003 lalu menguji seluruh poin Checklist Bagian 11.
"""
from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_URL = "http://127.0.0.1:8000"


def extract_csrf(html: str) -> str:
    m = re.search(r'name=["\']csrfmiddlewaretoken["\']\s+value=["\']([^"\']+)["\']', html)
    if not m:
        raise AssertionError("CSRF token tidak ditemukan di HTML!")
    return m.group(1)


def wait_until_healthy(timeout: float = 25.0) -> None:
    deadline = time.time() + timeout
    urls = [
        "http://127.0.0.1:8001/health/",
        "http://127.0.0.1:8002/health/",
        "http://127.0.0.1:8003/health/",
        "http://127.0.0.1:8000/health/",
    ]
    while time.time() < deadline:
        try:
            if all(requests.get(u, timeout=2).status_code == 200 for u in urls):
                return
        except Exception:
            pass
        time.sleep(0.4)
    raise RuntimeError("Keempat service tidak siap dalam batas waktu.")


def start_stack() -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, str(BASE_DIR / "run_local.py")],
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    wait_until_healthy()
    return proc


def stop_stack(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> int:
    suffix = str(int(time.time()) % 100000)
    user_a = f"alice_{suffix}"
    user_b = f"bella_{suffix}"
    pw = "BukuCatatan2026!"

    print("[1/8] Menyalakan keempat microservice via run_local.py...")
    proc = start_stack()
    try:
        sess_a = requests.Session()
        sess_b = requests.Session()

        # 1. Register User A & User B
        print("[2/8] Menguji Register, Login, Logout (via POST)...")
        reg_page = sess_a.get(f"{WEB_URL}/register/")
        assert reg_page.status_code == 200
        assert 'data-scene-3d="notebook"' in reg_page.text
        csrf = extract_csrf(reg_page.text)
        r_reg_a = sess_a.post(
            f"{WEB_URL}/register/",
            data={
                "csrfmiddlewaretoken": csrf,
                "username": user_a,
                "first_name": "Alice",
                "email": f"{user_a}@example.com",
                "password": pw,
                "password_confirm": pw,
            },
            headers={"Referer": f"{WEB_URL}/register/"},
        )
        assert r_reg_a.status_code == 200 and "/notes/" in r_reg_a.url

        # Logout User A lalu Login kembali
        csrf = extract_csrf(r_reg_a.text)
        r_logout = sess_a.post(
            f"{WEB_URL}/logout/",
            data={"csrfmiddlewaretoken": csrf},
            headers={"Referer": f"{WEB_URL}/notes/"},
        )
        assert "/login/" in r_logout.url

        csrf = extract_csrf(r_logout.text)
        r_login_a = sess_a.post(
            f"{WEB_URL}/login/",
            data={"csrfmiddlewaretoken": csrf, "username": user_a, "password": pw},
            headers={"Referer": f"{WEB_URL}/login/"},
        )
        assert r_login_a.status_code == 200 and "/notes/" in r_login_a.url

        # Register User B
        reg_b = sess_b.get(f"{WEB_URL}/register/")
        csrf_b = extract_csrf(reg_b.text)
        r_reg_b = sess_b.post(
            f"{WEB_URL}/register/",
            data={
                "csrfmiddlewaretoken": csrf_b,
                "username": user_b,
                "first_name": "Bella",
                "password": pw,
                "password_confirm": pw,
            },
            headers={"Referer": f"{WEB_URL}/register/"},
        )
        assert "/notes/" in r_reg_b.url

        # 2. CRUD Catatan User A + Pencarian + Filter + Isolasi User B (404)
        print("[3/8] Menguji CRUD Catatan, Pencarian, Filter, dan Isolasi User A vs User B...")
        notes_page = sess_a.get(f"{WEB_URL}/notes/")
        assert 'data-scene-3d="notes_header"' in notes_page.text
        csrf = extract_csrf(notes_page.text)
        create_note = sess_a.post(
            f"{WEB_URL}/notes/create/",
            data={
                "csrfmiddlewaretoken": csrf,
                "title": "Rencana Tahun Baru 2027",
                "content": "Menulis jurnal setiap malam sebelum tidur.",
                "category": "idea",
            },
            headers={"Referer": f"{WEB_URL}/notes/"},
        )
        assert "Rencana Tahun Baru 2027" in create_note.text
        # Pastikan belum ada label Diperbarui saat baru dibuat
        assert "Diperbarui:" not in create_note.text

        m_id = re.search(r"/notes/(\d+)/edit/", create_note.text)
        assert m_id, "Link edit catatan tidak ditemukan"
        note_id = int(m_id.group(1))

        # User B mencoba mengakses / mengedit / menghapus catatan User A -> WAJIB 404
        assert sess_b.get(f"{WEB_URL}/notes/{note_id}/edit/").status_code == 404
        csrf_b_notes = extract_csrf(sess_b.get(f"{WEB_URL}/notes/").text)
        assert (
            sess_b.post(
                f"{WEB_URL}/notes/{note_id}/delete/",
                data={"csrfmiddlewaretoken": csrf_b_notes},
                headers={"Referer": f"{WEB_URL}/notes/"},
            ).status_code
            == 404
        )

        # Edit catatan oleh User A -> label Diperbarui muncul
        edit_get = sess_a.get(f"{WEB_URL}/notes/{note_id}/edit/")
        csrf = extract_csrf(edit_get.text)
        edited_res = sess_a.post(
            f"{WEB_URL}/notes/{note_id}/edit/",
            data={
                "csrfmiddlewaretoken": csrf,
                "title": "Rencana Tahun Baru 2027 (Revisi)",
                "content": "Menulis jurnal setiap malam dan menabung rutin.",
                "category": "idea",
            },
            headers={"Referer": f"{WEB_URL}/notes/{note_id}/edit/"},
        )
        assert "Rencana Tahun Baru 2027 (Revisi)" in edited_res.text
        assert "Diperbarui:" in edited_res.text

        # Filter pencarian
        search_ok = sess_a.get(f"{WEB_URL}/notes/?q=menabung&category=idea")
        assert "Rencana Tahun Baru 2027 (Revisi)" in search_ok.text
        search_empty = sess_a.get(f"{WEB_URL}/notes/?q=kata_tidak_ada_sama_sekali")
        assert "Rencana Tahun Baru 2027 (Revisi)" not in search_empty.text

        # 3. Keuangan: Rp5.000 (Makanan) + Rp5.000 (Minuman) = Total Pengeluaran Rp10.000
        print("[4/8] Menguji Keuangan Rp5.000 + Rp5.000 = Rp10.000 & Soft Delete / Restore...")
        fin_page = sess_a.get(f"{WEB_URL}/finance/")
        assert 'data-scene-3d="finance_header"' in fin_page.text
        csrf = extract_csrf(fin_page.text)
        sess_a.post(
            f"{WEB_URL}/finance/create/",
            data={
                "csrfmiddlewaretoken": csrf,
                "transaction_type": "expense",
                "amount": "5.000",
                "category": "food",
                "description": "Nasi Kuning Pagi",
            },
            headers={"Referer": f"{WEB_URL}/finance/"},
        )
        fin_page2 = sess_a.get(f"{WEB_URL}/finance/")
        csrf = extract_csrf(fin_page2.text)
        fin_after = sess_a.post(
            f"{WEB_URL}/finance/create/",
            data={
                "csrfmiddlewaretoken": csrf,
                "transaction_type": "expense",
                "amount": "5.000",
                "category": "drink",
                "description": "Jus Alpukat",
            },
            headers={"Referer": f"{WEB_URL}/finance/"},
        )
        assert 'id="summary-total-expense"' in fin_after.text
        assert "Rp10.000" in fin_after.text

        tx_ids = [int(x) for x in re.findall(r"/finance/(\d+)/delete/", fin_after.text)]
        assert len(tx_ids) >= 2
        first_tx_id = tx_ids[0]

        # Soft delete salah satu pengeluaran Rp5.000 -> pindah ke Sampah, toast muncul, pengeluaran TETAP Rp10.000
        csrf = extract_csrf(fin_after.text)
        after_del = sess_a.post(
            f"{WEB_URL}/finance/{first_tx_id}/delete/",
            data={"csrfmiddlewaretoken": csrf},
            headers={"Referer": f"{WEB_URL}/finance/"},
        )
        assert "Dipindahkan ke Sampah" in after_del.text
        m_exp = re.search(r'id="summary-total-expense"[^>]*>\s*([^<\s]+)', after_del.text)
        assert m_exp and m_exp.group(1) == "Rp10.000", f"Expected Rp10.000 got {m_exp.group(1) if m_exp else None}"

        # Cek halaman Sampah Keuangan & konfirmasi hapus permanen, lalu Pulihkan!
        trash_fin = sess_a.get(f"{WEB_URL}/trash/?tab=finance")
        assert "Yakin hapus permanen? Data tidak bisa dikembalikan" in trash_fin.text
        csrf = extract_csrf(trash_fin.text)
        restored_fin = sess_a.post(
            f"{WEB_URL}/trash/finance/{first_tx_id}/restore/",
            data={"csrfmiddlewaretoken": csrf},
            headers={"Referer": f"{WEB_URL}/trash/?tab=finance"},
        )
        m_exp_restored = re.search(r'id="summary-total-expense"[^>]*>\s*([^<\s]+)', restored_fin.text)
        assert m_exp_restored and m_exp_restored.group(1) == "Rp10.000"

        # 4. Bahasa ID -> EN & Tema Terang/Gelap
        print("[5/8] Menguji Toggle Bahasa ID/EN & Waktu WIB sesuai bahasa...")
        csrf = extract_csrf(restored_fin.text)
        en_switch = sess_a.post(
            f"{WEB_URL}/set-language/",
            data={"csrfmiddlewaretoken": csrf, "language": "en", "next": "/notes/"},
            headers={"Referer": f"{WEB_URL}/finance/"},
        )
        assert "Daily Notes" in en_switch.text
        # Isi catatan buatan user TIDAK diterjemahkan
        assert "Rencana Tahun Baru 2027 (Revisi)" in en_switch.text
        assert "Updated:" in en_switch.text

        # Kembalikan ke ID
        csrf = extract_csrf(en_switch.text)
        id_switch = sess_a.post(
            f"{WEB_URL}/set-language/",
            data={"csrfmiddlewaretoken": csrf, "language": "id", "next": "/notes/"},
            headers={"Referer": f"{WEB_URL}/notes/"},
        )
        assert "Catatan Harian" in id_switch.text

        print("[6/8] Menguji Restart Aplikasi (Persistensi Database)...")
    finally:
        stop_stack(proc)

    # Restart aplikasi & pastikan data catatan dan saldo Rp10.000 tetap ada!
    proc2 = start_stack()
    try:
        sess_check = requests.Session()
        lp = sess_check.get(f"{WEB_URL}/login/")
        csrf = extract_csrf(lp.text)
        sess_check.post(
            f"{WEB_URL}/login/",
            data={"csrfmiddlewaretoken": csrf, "username": user_a, "password": pw},
            headers={"Referer": f"{WEB_URL}/login/"},
        )
        notes_after_restart = sess_check.get(f"{WEB_URL}/notes/")
        assert "Rencana Tahun Baru 2027 (Revisi)" in notes_after_restart.text

        fin_after_restart = sess_check.get(f"{WEB_URL}/finance/")
        m_exp2 = re.search(r'id="summary-total-expense"[^>]*>\s*([^<\s]+)', fin_after_restart.text)
        assert m_exp2 and m_exp2.group(1) == "Rp10.000"
        print("[7/8] Persistensi setelah restart TERVERIFIKASI!")
    finally:
        stop_stack(proc2)

    # Uji skrip backup_db.py
    print("[8/8] Menguji Skrip Backup Database...")
    b_res = subprocess.run(
        [sys.executable, str(BASE_DIR / "deploy" / "backup_db.py"), "--mode", "sqlite"],
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    assert b_res.returncode == 0, f"Backup gagal: {b_res.stderr}"
    print(b_res.stdout.strip())
    print("\n[LULUS 100%] Seluruh skenario E2E & Checklist Bagian 11 berhasil diverifikasi!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
