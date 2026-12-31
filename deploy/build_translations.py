#!/usr/bin/env python3
"""
Pembangun & Kompilator Lokalisasi Django (.po dan .mo) untuk My Notes (ID & EN).
Memastikan seluruh string UI, tombol, pesan error, toast, modal, dan kategori
memiliki terjemahan Bahasa Indonesia & Bahasa Inggris tanpa bergantung pada binary OS msgfmt.
"""
from __future__ import annotations

import re
from pathlib import Path
import polib

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "services" / "web"
LOCALE_DIR = WEB_DIR / "locale"

EN_TRANSLATIONS: dict[str, str] = {
    # Umum & Navigasi
    "Bahasa Indonesia": "Indonesian",
    "English": "English",
    "Buku Catatan & Keuangan": "Notebook & Finance Tracker",
    "Buku Catatan Hidup": "Living Digital Notebook",
    "Pemilik Buku": "Notebook Owner",
    "Menu Utama": "Main Menu",
    "Catatan Harian": "Daily Notes",
    "Catatan": "Notes",
    "Keuangan": "Finance",
    "Sampah": "Trash",
    "Ubah mode terang atau gelap": "Switch light or dark mode",
    "Malam": "Night",
    "Terang": "Light",
    "Mode Malam": "Night Mode",
    "Mode Terang": "Light Mode",
    "Ubah Tema": "Switch Theme",
    "Ganti Bahasa (ID / EN)": "Switch Language (ID / EN)",
    "Keluar Buku Catatan": "Close Notebook (Log Out)",
    "Keluar": "Log Out",
    "Navigasi Bawah": "Bottom Navigation",
    "Tutup": "Close",
    "Batal": "Cancel",
    "Edit": "Edit",
    "Hapus": "Delete",
    "Baca": "Read",
    "Filter": "Filter",
    "Terapkan": "Apply",
    "Reset Filter": "Reset Filter",
    "Sebelumnya": "Previous",
    "Berikutnya": "Next",
    "Dibuat": "Created",
    "Diperbarui": "Updated",
    "Dihapus": "Deleted",
    # Ilustrasi Fallback 3D
    "Ilustrasi Buku Catatan": "Notebook Illustration",
    "Ilustrasi Pena dan Kertas": "Pen and Paper Illustration",
    "Ilustrasi Celengan dan Koin": "Piggy Bank and Coin Illustration",
    # Auth (Login & Register)
    "Masuk": "Sign In",
    "Buku Catatan Hidupmu": "Your Living Notebook",
    "Ruang pribadi yang hangat untuk menulis cerita harian dan merapikan catatan keuanganmu setiap hari.": "A warm personal space to write your daily stories and organize your finances every day.",
    "Selamat Datang": "Welcome",
    "Masuk ke My Notes": "Sign In to My Notes",
    "Buka kembali lembar catatan dan buku kas pribadimu.": "Reopen your personal note sheets and cash ledger.",
    "Username atau Email": "Username or Email",
    "Contoh: nabila": "Example: nabila",
    "Password": "Password",
    "Buka Buku Catatan": "Open My Notebook",
    "Belum punya buku catatan?": "Don't have a notebook yet?",
    "Daftar Sekarang": "Create One Now",
    "Daftar Akun Baru": "Create New Account",
    "Mulai Lembar Pertama": "Start Your First Page",
    "Setiap akun memiliki buku catatan dan catatan keuangan yang terisolasi dan aman.": "Every account gets an isolated, private notebook and finance ledger.",
    "Buat Buku Catatan Baru": "Create a New Notebook",
    "Isi data singkat di bawah ini untuk membuat akun.": "Fill in the short details below to create your account.",
    "Username": "Username",
    "Nama Panggilan": "Display Name",
    "Email (Opsional)": "Email (Optional)",
    "Minimal 8 karakter": "At least 8 characters",
    "Ulangi Password": "Confirm Password",
    "Ketik ulang password": "Retype your password",
    "Daftar & Buka Buku Catatan": "Sign Up & Open Notebook",
    "Sudah punya akun?": "Already have an account?",
    "Masuk di sini": "Sign in here",
    "Username wajib diisi.": "Username is required.",
    "Password wajib diisi.": "Password is required.",
    "Konfirmasi password tidak sama.": "Password confirmation does not match.",
    "Selamat datang di My Notes! Buku catatan pribadimu sudah siap.": "Welcome to My Notes! Your personal notebook is ready.",
    "Pendaftaran gagal. Periksa kembali data Anda.": "Registration failed. Please check your inputs.",
    "Username dan password wajib diisi.": "Username and password are required.",
    "Selamat datang kembali!": "Welcome back!",
    "Terlalu banyak percobaan login gagal. Silakan tunggu beberapa menit sebelum mencoba kembali.": "Too many failed login attempts. Please wait a few minutes before trying again.",
    "Username atau password salah.": "Incorrect username or password.",
    "Anda telah keluar dari buku catatan.": "You have logged out of your notebook.",
    # Kategori Catatan
    "Harian": "Daily",
    "Ide": "Idea",
    "Tugas": "Task",
    "Lainnya": "Other",
    # Kategori Keuangan
    "Makanan": "Food",
    "Minuman": "Drink",
    "Transportasi": "Transport",
    "Gaji": "Salary",
    "Belanja": "Shopping",
    "Tagihan": "Bills",
    "Hiburan": "Entertainment",
    "Kesehatan": "Health",
    # Halaman Catatan Harian
    "Lembar Harian": "Daily Sheets",
    "Tulis Catatan Baru": "Write New Note",
    "Lembar Catatan Baru": "New Note Sheet",
    "Judul Catatan": "Note Title",
    "Apa cerita atau ide hari ini?": "What's your story or idea today?",
    "Kategori": "Category",
    "Isi Catatan": "Note Content",
    "Tuliskan catatanmu di lembar bergaris ini...": "Write your thoughts on this ruled sheet...",
    "Simpan ke Buku": "Save to Notebook",
    "Cari Judul / Isi": "Search Title / Content",
    "Kata kunci catatan...": "Search keywords...",
    "Semua Kategori": "All Categories",
    "Dari Tanggal": "From Date",
    "Sampai Tanggal": "To Date",
    "Pindahkan ke Sampah": "Move to Trash",
    "Navigasi Halaman Catatan": "Notes Page Navigation",
    "Belum ada lembar catatan yang ditemukan": "No note sheets found yet",
    "Mulailah menulis cerita pertamamu hari ini di lembar bergaris di atas.": "Start writing your first story today on the ruled sheet above.",
    "Edit Catatan": "Edit Note",
    "Kembali ke Catatan Harian": "Back to Daily Notes",
    "Perbarui Lembar Catatan": "Update Note Sheet",
    "Simpan Perubahan": "Save Changes",
    "Judul dan isi catatan wajib diisi.": "Note title and content are required.",
    "Catatan baru berhasil disimpan.": "New note saved successfully.",
    "Gagal menyimpan catatan. Periksa kembali isian Anda.": "Failed to save note. Please check your inputs.",
    "Catatan tidak ditemukan.": "Note not found.",
    "Judul dan isi catatan tidak boleh kosong.": "Note title and content cannot be empty.",
    "Catatan berhasil diperbarui.": "Note updated successfully.",
    "Gagal memperbarui catatan.": "Failed to update note.",
    "Dipindahkan ke Sampah": "Moved to Trash",
    "Gagal memindahkan catatan ke Sampah.": "Failed to move note to Trash.",
    # Halaman Keuangan
    "Buku Kas Pribadi": "Personal Cashbook",
    "Pencatat Keuangan": "Finance Tracker",
    "Catat Transaksi": "Record Transaction",
    "Total Pemasukan": "Total Income",
    "Total Pengeluaran": "Total Expense",
    "Sisa Saldo": "Remaining Balance",
    "Catat Transaksi Baru": "Record New Transaction",
    "Jenis Transaksi": "Transaction Type",
    "Pengeluaran": "Expense",
    "Pemasukan": "Income",
    "Nominal (Rp)": "Amount (Rp)",
    "Keterangan": "Description",
    "Contoh: Makan siang": "Example: Lunch",
    "Simpan Transaksi": "Save Transaction",
    "Pemasukan vs Pengeluaran Bulanan": "Monthly Income vs Expense",
    "Perbandingan 6 bulan terakhir (WIB)": "Last 6 months comparison (WIB)",
    "Komposisi Kategori": "Category Composition",
    "Proporsi pengeluaran berdasarkan kategori": "Expense share by category",
    "Keluar": "Out",
    "Belum ada pengeluaran untuk ditampilkan di grafik kategori.": "No expenses recorded yet for the category chart.",
    "Cari Keterangan": "Search Description",
    "Cari transaksi...": "Search transactions...",
    "Jenis": "Type",
    "Semua Jenis": "All Types",
    "Sampai": "To",
    "Lembar Buku Kas": "Cash Ledger Sheet",
    "Waktu (WIB)": "Time (WIB)",
    "Nominal": "Amount",
    "Aksi": "Actions",
    "Belum ada transaksi tercatat": "No transactions recorded yet",
    "Catat pemasukan atau pengeluaran pertamamu di atas.": "Record your first income or expense above.",
    "Edit Transaksi": "Edit Transaction",
    "Kembali ke Keuangan": "Back to Finance",
    "Edit Transaksi Keuangan": "Edit Financial Transaction",
    "Nominal transaksi wajib diisi dan harus lebih besar dari Rp0.": "Transaction amount is required and must be greater than Rp0.",
    "Keterangan transaksi wajib diisi.": "Transaction description is required.",
    "Transaksi berhasil dicatat.": "Transaction recorded successfully.",
    "Gagal menyimpan transaksi. Periksa kembali nominal dan keterangan.": "Failed to save transaction. Please check amount and description.",
    "Transaksi tidak ditemukan.": "Transaction not found.",
    "Nominal (> 0) dan keterangan transaksi wajib diisi.": "Positive amount (> 0) and description are required.",
    "Transaksi berhasil diperbarui.": "Transaction updated successfully.",
    "Gagal memperbarui transaksi.": "Failed to update transaction.",
    "Gagal memindahkan transaksi ke Sampah.": "Failed to move transaction to Trash.",
    # Halaman Sampah & Modal Konfirmasi
    "Arsip Sementara": "Temporary Archive",
    "Tempat Sampah": "Trash Bin",
    "Pulihkan lembar yang terhapus atau bersihkan daftar secara permanen. Nominal transaksi yang sudah tercatat tetap diperhitungkan pada saldo.": "Restore deleted items or permanently clear the list. Recorded transaction amounts remain accounted for in your balance.",
    "Sampah Catatan": "Notes Trash",
    "Sampah Keuangan": "Finance Trash",
    "Pulihkan": "Restore",
    "Hapus Permanen": "Delete Permanently",
    "Sampah Catatan bersih": "Notes Trash is empty",
    "Tidak ada catatan yang dihapus saat ini.": "There are no deleted notes right now.",
    "Sampah Keuangan bersih": "Finance Trash is empty",
    "Tidak ada transaksi yang dihapus saat ini.": "There are no deleted transactions right now.",
    "Konfirmasi Hapus Permanen": "Confirm Permanent Deletion",
    "Yakin hapus permanen? Data tidak bisa dikembalikan": "Are you sure you want to permanently delete this? This data cannot be recovered",
    "Ya, Hapus Permanen": "Yes, Delete Permanently",
    "Catatan tidak ditemukan di Sampah.": "Note not found in Trash.",
    "Catatan berhasil dipulihkan ke Catatan Harian.": "Note restored to Daily Notes.",
    "Gagal memulihkan catatan.": "Failed to restore note.",
    "Catatan telah dihapus secara permanen.": "Note permanently deleted.",
    "Gagal menghapus catatan secara permanen.": "Failed to permanently delete note.",
    "Transaksi tidak ditemukan di Sampah.": "Transaction not found in Trash.",
    "Transaksi berhasil dipulihkan ke daftar Keuangan.": "Transaction restored to the Finance list.",
    "Gagal memulihkan transaksi.": "Failed to restore transaction.",
    "Transaksi telah dihapus secara permanen.": "Transaction permanently deleted.",
    "Gagal menghapus transaksi secara permanen.": "Failed to permanently delete transaction.",
    # Panel Khusus Pemilik Aplikasi (Owner Users)
    "Khusus Pemilik": "Owner Only",
    "Pengguna Aplikasi": "App Users",
    "Pengguna": "Users",
    "Halaman tidak ditemukan.": "Page not found.",
    "Panel Khusus Pemilik Aplikasi": "App Owner Exclusive Panel",
    "Daftar Pengguna My Notes": "My Notes Registered Users",
    "Halaman ini hanya terlihat oleh Anda. Menampilkan username dan waktu login tanpa memperlihatkan password maupun isi catatan pribadi teman.": "This page is visible only to you. Shows usernames and login times without exposing passwords or friends' private notes.",
    "Total Orang Mencoba": "Total People Joined",
    "akun": "accounts",
    "Login Hari Ini (WIB)": "Logged In Today (WIB)",
    "orang": "people",
    "Total Aktivitas Login": "Total Login Sessions",
    "kali": "times",
    "Cari username atau nama panggilan...": "Search username or display name...",
    "Cari": "Search",
    "Buku Tamu Pengguna": "Users Guestbook",
    "Pertama Daftar (WIB)": "First Joined (WIB)",
    "Terakhir Login (WIB)": "Last Login (WIB)",
    "Jumlah Login": "Login Count",
    "Pemilik": "Owner",
    "Belum ada pengguna yang cocok dengan pencarian.": "No users match your search.",
    # Pesan Resiliensi Antar-Service
    "Layanan sedang sibuk (batas waktu habis). Silakan coba sesaat lagi.": "Service is busy (request timed out). Please try again shortly.",
    "Layanan sedang tidak dapat dihubungi sementara waktu. Halaman lain tetap dapat digunakan.": "Service is temporarily unreachable. Other pages remain available.",
    "Respons layanan tidak valid.": "Invalid service response.",
    "Layanan Keuangan sedang tidak dapat dihubungi sementara waktu.": "Finance Service is temporarily unreachable.",
    "Layanan Catatan sedang tidak dapat dihubungi sementara waktu.": "Notes Service is temporarily unreachable.",
    # Blocktrans tanpa plural
    "Halaman %(p)s dari %(total)s": "Page %(p)s of %(total)s",
}

EN_PLURAL_TRANSLATIONS: list[tuple[str, str, str, str]] = [
    (
        "%(total)s catatan tersimpan di bukumu",
        "%(total)s catatan tersimpan di bukumu",
        "%(total)s note saved in your notebook",
        "%(total)s notes saved in your notebook",
    ),
    (
        "%(total)s transaksi tercatat aktif",
        "%(total)s transaksi tercatat aktif",
        "%(total)s active transaction recorded",
        "%(total)s active transactions recorded",
    ),
]


def scan_untranslated() -> list[str]:
    found: set[str] = set()
    py_re = re.compile(r"""_\(\s*(['"])(.*?)\1\s*\)""")
    trans_re = re.compile(r"""\{%\s*trans\s+(['"])(.*?)\1\s*%\}""")

    for path in list(WEB_DIR.rglob("*.py")) + list(WEB_DIR.rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        for m in py_re.finditer(text):
            found.add(m.group(2))
        for m in trans_re.finditer(text):
            found.add(m.group(2))

    missing = [s for s in sorted(found) if s not in EN_TRANSLATIONS]
    return missing


def write_locale(lang_code: str, is_english: bool) -> None:
    target_dir = LOCALE_DIR / lang_code / "LC_MESSAGES"
    target_dir.mkdir(parents=True, exist_ok=True)

    po = polib.POFile()
    po.metadata = {
        "Project-Id-Version": "My Notes 1.0",
        "Report-Msgid-Bugs-To": "",
        "POT-Creation-Date": "2026-12-31 13:30+0700",
        "PO-Revision-Date": "2026-12-31 13:30+0700",
        "Last-Translator": "My Notes Engineering",
        "Language-Team": lang_code,
        "Language": lang_code,
        "MIME-Version": "1.0",
        "Content-Type": "text/plain; charset=UTF-8",
        "Content-Transfer-Encoding": "8bit",
        "Plural-Forms": "nplurals=2; plural=(n != 1);" if is_english else "nplurals=1; plural=0;",
    }

    for msgid, en_str in sorted(EN_TRANSLATIONS.items()):
        po.append(
            polib.POEntry(
                msgid=msgid,
                msgstr=en_str if is_english else msgid,
            )
        )

    for sg_id, pl_id, sg_en, pl_en in EN_PLURAL_TRANSLATIONS:
        if is_english:
            po.append(
                polib.POEntry(
                    msgid=sg_id,
                    msgid_plural=pl_id,
                    msgstr_plural={0: sg_en, 1: pl_en},
                )
            )
        else:
            po.append(
                polib.POEntry(
                    msgid=sg_id,
                    msgid_plural=pl_id,
                    msgstr_plural={0: sg_id},
                )
            )

    po_path = target_dir / "django.po"
    mo_path = target_dir / "django.mo"
    po.save(str(po_path))
    po.save_as_mofile(str(mo_path))
    print(f"[OK] {lang_code}: {po_path} & {mo_path} ({len(po)} entri)")


def main() -> int:
    missing = scan_untranslated()
    if missing:
        print("[PERINGATAN] String belum ada di kamus EN:")
        for item in missing:
            print(f"  - {item!r}")
        return 1

    write_locale("id", is_english=False)
    write_locale("en", is_english=True)
    print("[SELESAI] Seluruh file .po dan .mo untuk ID dan EN berhasil dibangun!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
