# My Notes (S_A_N_A) — Buku Catatan Harian & Pencatat Keuangan (Django Microservices)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/SriAstutik09/S_A_N_A-my-notes)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/SriAstutik09/S_A_N_A-my-notes)

**My Notes** adalah aplikasi web buku catatan digital multi-user bergaya *"Buku Catatan Hidup"* yang menggabungkan **Catatan Harian** dan **Pencatat Keuangan** dalam satu ruang pribadi yang hangat, estetik, dan aman.

Dibangun di atas arsitektur **4 Microservice Django 5.2 LTS** yang saling terisolasi database-nya, mendukung **Mode Terang & Malam** tanpa kedipan, **Dua Bahasa (Indonesia & Inggris)**, **Soft Delete & Tempat Sampah**, serta **Elemen 3D Interaktif (Three.js)** lengkap dengan fallback SVG.

---

## Daftar Isi
1. [Arsitektur Microservice](#1-arsitektur-microservice)
2. [Cara Menjalankan Lokal (Tanpa Docker — Otomatis)](#2-cara-menjalankan-lokal-tanpa-docker--otomatis)
3. [Cara Menjalankan dengan Docker Compose (MySQL 8.4 + Caddy)](#3-cara-menjalankan-dengan-docker-compose-mysql-84--caddy)
4. [Cara Deploy ke VPS dengan Domain hingga Mendapat HTTPS Otomatis](#4-cara-deploy-ke-vps-dengan-domain-hingga-mendapat-https-otomatis)
5. [Cara Backup dan Restore Database](#5-cara-backup-dan-restore-database)
6. [Cara Update Aplikasi Tanpa Kehilangan Data](#6-cara-update-aplikasi-tanpa-kehilangan-data)
7. [Menjalankan Test Otomatis](#7-menjalankan-test-otomatis)
8. [Solusi Error Umum (Troubleshooting)](#8-solusi-error-umum-troubleshooting)

---

## 1. Arsitektur Microservice

Aplikasi terdiri dari 4 project Django mandiri yang berkomunikasi melalui jaringan internal REST API menggunakan **Internal JWT berumur 60 detik** (`HS256` + validasi `aud`):

| Service | Tugas Utama | Database | Port Lokal |
|---|---|---|---|
| `web` (Gateway) | Satu-satunya pintu publik: halaman HTML, session, tema, bahasa (ID/EN), memanggil API service lain | `web_db` | `8000` |
| `auth_service` | Registrasi, verifikasi login, rate-limiting percobaan login, hash password (`django.contrib.auth`) | `auth_db` | `8001` |
| `notes_service` | CRUD catatan harian, pencarian, filter kategori/tanggal, pagination, soft delete, restore, hapus permanen | `notes_db` | `8002` |
| `finance_service` | CRUD transaksi, agregasi saldo ORM `Sum('amount')`, grafik bulanan & kategori, soft delete, restore, hapus permanen | `finance_db` | `8003` |

Struktur direktori utama:
```text
my-notes/
├── services/
│   ├── web/              # Gateway publik + template + Tailwind CSS + Three.js + i18n
│   ├── auth_service/     # Microservice autentikasi
│   ├── notes_service/    # Microservice catatan harian
│   └── finance_service/  # Microservice pencatat keuangan
├── deploy/
│   ├── mysql-init.sh     # Pembuat otomatis 4 database & 4 user MySQL terisolasi
│   ├── Caddyfile         # Reverse proxy & HTTPS otomatis
│   ├── backup_db.py      # Skrip backup database (SQLite & MySQL Docker)
│   ├── restore_db.py     # Skrip restore database (SQLite & MySQL Docker)
│   └── build_translations.py
├── docker-compose.yml
├── run_local.py          # Launcher otomatis lokal (Windows, macOS, Linux)
├── .env.example
├── .gitignore
└── README.md
```

---

## 2. Cara Menjalankan Lokal (Tanpa Docker — Otomatis)

Anda **tidak perlu** membuat database atau file `.env` secara manual.

### Prasyarat
- **Python 3.12+** terpasang di komputer Anda (Windows, macOS, atau Linux).

### Langkah-langkah (Ramah Pemula)

1. **Buka terminal / PowerShell** di folder proyek ini.

2. **Buat dan aktifkan virtual environment:**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Instal dependensi Python:**
   ```bash
   pip install -r services/web/requirements.txt
   ```

4. **Jalankan aplikasi dengan satu perintah:**
   ```bash
   python run_local.py
   ```
   Apa yang otomatis dilakukan oleh `run_local.py`?
   - Membuat file `.env` berisi secret acak yang aman jika belum ada.
   - Menjalankan migrasi database untuk keempat service (4 file SQLite otomatis dibuat).
   - Menyalakan keempat service sekaligus (`8000`, `8001`, `8002`, `8003`).

5. **Buka browser** ke alamat:
   - **http://127.0.0.1:8000**

6. Tekan **`Ctrl + C`** di terminal kapan saja untuk menghentikan semua service dengan rapi.

*(Opsional)* Jika Anda mengubah kelas CSS Tailwind di template dan ingin mem-build ulang file CSS:
```bash
npm install
npm run build:css
```
*(Hasil CSS produksi `services/web/static/css/app.css` sudah disertakan di repositori sehingga pengguna tidak wajib menginstal Node.js untuk menjalankan aplikasi).*

---

## 3. Cara Menjalankan dengan Docker Compose (MySQL 8.4 + Caddy)

Di mode Docker, aplikasi memakai **MySQL 8.4** dengan 4 database (`utf8mb4`) dan 4 user MySQL terpisah yang dibuat otomatis oleh `deploy/mysql-init.sh`. Hanya **Caddy** yang membuka port ke luar; MySQL dan ketiga API internal tertutup rapat di jaringan internal Docker.

1. Salin `.env.example` menjadi `.env`:
   ```bash
   cp .env.example .env
   ```
2. Sesuaikan password & secret di `.env` (pastikan `DOMAIN_NAME=localhost` jika mencoba di komputer lokal).
3. Jalankan:
   ```bash
   docker compose up -d --build
   ```
4. Cek status kesehatan seluruh container:
   ```bash
   docker compose ps
   ```
5. Buka **https://localhost** di browser.

---

## 4. Cara Deploy ke VPS dengan Domain hingga Mendapat HTTPS Otomatis

Panduan langkah demi langkah untuk pemula (misal VPS Ubuntu 22.04 / 24.04 di DigitalOcean, Hetzner, Vultr, atau IDCloudHost):

### Langkah 1: Arahkan Domain ke IP VPS
1. Buka panel DNS tempat Anda membeli domain (misal Cloudflare, Niagahoster, Namecheap).
2. Tambahkan **A Record**:
   - **Name / Host**: `@` (atau subdomain seperti `catatan`)
   - **Value / Target**: IP Publik VPS Anda (contoh `203.0.113.25`)
   - **Proxy Status** (jika memakai Cloudflare): Matikan awan oranye (*DNS Only*) terlebih dahulu agar Caddy dapat memverifikasi sertifikat SSL Let's Encrypt secara langsung.

### Langkah 2: Instal Docker & Buka Firewall di VPS
Masuk ke VPS via SSH (`ssh root@IP_VPS_ANDA`), lalu jalankan:
```bash
# Instal Docker & Docker Compose resmi
curl -fsSL https://get.docker.com | sh

# Izinkan hanya SSH (22), HTTP (80), dan HTTPS (443)
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
```

### Langkah 3: Unduh Proyek & Siapkan `.env` Produksi
```bash
git clone <URL_REPO_ANDA> /opt/my-notes
cd /opt/my-notes
cp .env.example .env
```
Buka `.env` dengan `nano .env` lalu atur:
- `DJANGO_DEBUG=False`
- `COOKIE_SECURE=True`
- `DOMAIN_NAME=catatan.domainanda.com` *(ganti dengan domain Anda)*
- `ALLOWED_HOSTS=catatan.domainanda.com,web,localhost,127.0.0.1`
- `CSRF_TRUSTED_ORIGINS=https://catatan.domainanda.com`
- Isi `WEB_SECRET_KEY`, `AUTH_SECRET_KEY`, `NOTES_SECRET_KEY`, `FINANCE_SECRET_KEY`, `INTERNAL_JWT_SECRET`, dan kelima password MySQL dengan string acak panjang (bisa dibuat dengan perintah `openssl rand -base64 48`).

Simpan dengan `Ctrl + O`, `Enter`, lalu `Ctrl + X`.

### Langkah 4: Nyalakan Aplikasi & Dapatkan Link HTTPS
```bash
docker compose up -d --build
```
Tunggu sekitar 20–40 detik hingga MySQL sehat dan migrasi otomatis selesai. Caddy akan otomatis meminta dan memasang sertifikat SSL resmi dari Let's Encrypt.

Sekarang buka **`https://catatan.domainanda.com`** — aplikasi My Notes Anda sudah aktif dengan gembok **HTTPS** otomatis!

---

## 5. Cara Backup dan Restore Database

Proyek ini menyertakan skrip `deploy/backup_db.py` dan `deploy/restore_db.py` yang menyimpan keempat database sekaligus ke dalam satu arsip `.tar.gz` di folder `backups/`.

### A. Backup Database
- **Lokal (SQLite):**
  ```bash
  python deploy/backup_db.py --mode sqlite
  ```
- **VPS / Docker (MySQL 8.4):**
  ```bash
  python3 deploy/backup_db.py --mode docker
  ```
  *(Arsip tersimpan di `backups/mynotes_docker_YYYYMMDD_HHMMSS.tar.gz`).*

### B. Restore Database
- **Lokal (SQLite):**
  ```bash
  python deploy/restore_db.py backups/NAMA_ARSIP.tar.gz --mode sqlite
  ```
- **VPS / Docker (MySQL 8.4):**
  ```bash
  python3 deploy/restore_db.py backups/NAMA_ARSIP.tar.gz --mode docker
  ```

---

## 6. Cara Update Aplikasi Tanpa Kehilangan Data

Data MySQL disimpan di Docker named volume `mysql_data` sehingga **aman dan tidak akan terhapus** saat container dibangun ulang atau di-restart:

```bash
cd /opt/my-notes

# 1. Buat backup terlebih dahulu (disarankan)
python3 deploy/backup_db.py --mode docker

# 2. Ambil pembaruan kode terbaru
git pull origin main

# 3. Bangun ulang image & jalankan migrasi otomatis tanpa menghapus volume data
docker compose up -d --build
```
> **Penting:** Jangan pernah menjalankan `docker compose down -v` di server produksi karena flag `-v` akan menghapus volume database.

---

## 7. Menjalankan Test Otomatis

Untuk menjalankan seluruh test unit dan integrasi di keempat microservice sekaligus:
```bash
python run_local.py --test
```
Atau per service:
```bash
python services/auth_service/manage.py test
python services/notes_service/manage.py test
python services/finance_service/manage.py test
python services/web/manage.py test
```

---

## 8. Solusi Error Umum (Troubleshooting)

1. **Muncul pesan *"CSRF verification failed"* saat login di VPS:**
   - Pastikan `CSRF_TRUSTED_ORIGINS` di `.env` menyertakan domain lengkap dengan `https://`, misalnya `CSRF_TRUSTED_ORIGINS=https://catatan.domainanda.com`, lalu jalankan `docker compose up -d web`.

2. **Sertifikat HTTPS Caddy belum terbit:**
   - Pastikan DNS A Record domain sudah mengarah ke IP VPS (`ping catatan.domainanda.com`).
   - Pastikan port `80` dan `443` terbuka di firewall VPS (`ufw status` dan Security Group panel cloud).
   - Cek log Caddy dengan `docker compose logs caddy`.

3. **Port `8000`–`8003` sudah terpakai saat menjalankan `python run_local.py`:**
   - Tutup terminal sebelumnya yang masih menjalankan `run_local.py`, atau hentikan proses Python yang memakai port tersebut.

4. **Layanan salah satu microservice mati sementara:**
   - Gateway `web` dirancang tahan gangguan (*fault-tolerant*): halaman lain tetap berjalan normal dan aplikasi menampilkan pesan pemberitahuan ramah tanpa crash `500`. Nyalakan kembali service terkait dengan `docker compose up -d`.

5. **Tidak bisa login di browser lokal melalui HTTP biasa (`http://127.0.0.1:8000`):**
   - Pastikan untuk pengembangan lokal tanpa HTTPS nilai `COOKIE_SECURE=False` di `.env` (otomatis diatur demikian jika `.env` dibuat oleh `run_local.py`), karena browser modern menolak menyimpan cookie berlabel `Secure` pada koneksi non-HTTPS non-localhost.
