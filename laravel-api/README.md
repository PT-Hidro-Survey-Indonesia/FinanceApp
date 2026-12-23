# Hidrosurvey.id — Buku Kas REST API (Laravel 12)

Backend REST API untuk pencatatan **Pemasukan** & **Pengeluaran** (buku kas).
Versi ringkas dari sistem akuntansi finance: fokus ke uang masuk/keluar,
dengan master **Kategori**, **Klien**, dan **Proyek** sebagai penanda.

> Branch ini (`feat/laravel-backend`) berdampingan dengan sistem Flask milik
> tim finance di root repo. **Tidak ada kode finance yang dihapus/diubah.**
> Snapshot asli finance tersimpan di branch `finance/original` & tag `finance-awal`.

## Stack
- PHP 8.2+ · Laravel 12 · **PostgreSQL + PostGIS** · Laravel Sanctum (auth token)

> PostGIS disiapkan untuk data spasial divisi survei/GIS (coming soon); modul
> finance belum memakainya. Query sudah portabel (tanpa fungsi SQLite-spesifik).

## Setup

```bash
cd laravel-api

# 1. Jalankan database (PostgreSQL + PostGIS) via Docker
docker compose up -d

# 2. Siapkan aplikasi
composer install
cp .env.example .env        # jika .env belum ada (sudah diset ke pgsql)
php artisan key:generate
php artisan migrate:fresh --seed
php artisan serve           # http://127.0.0.1:8000
```

Kredensial DB default (lihat `docker-compose.yml` & `.env.example`):
`hidrosurvey` / `secret`, database `hidrosurvey`, port `5432`.

**Login default (seed):** `admin@hidrosurvey.id` / `hidrosurvey2026`

**Data contoh (seed):** 24 kategori, 3 klien (`CLT-0001` dst.), dan 3 proyek
(`PRJ-2026-0001` dst.) ikut di-seed, sehingga contoh di portal `/docs`
(`category_id`/`client_id`/`project_id` = 1) bisa langsung dicoba.

## Dokumentasi API (Scramble + Scalar)

OpenAPI di-generate otomatis dari kode (FormRequest, API Resource, route) oleh
**Scramble**, lalu ditampilkan sebagai portal referensi oleh **Scalar**.

| URL | Isi |
|-----|-----|
| `/docs` | **Portal Scalar** (sidebar, contoh request per bahasa, tombol Try it) |
| `/docs/api` | UI bawaan Scramble (Stoplight Elements) |
| `/docs/api.json` | Spesifikasi OpenAPI 3.1 (mentah) |

> Dokumen diperbarui otomatis saat kode berubah — tidak perlu anotasi manual.
> `POST /api/login` publik; endpoint lain butuh bearer token (klik **Authentication**).

## Postman

Import `Hidrosurvey-BukuKas-API.postman_collection.json` ke Postman.
Jalankan **Auth → Login** dulu — token otomatis tersimpan ke variabel `{{token}}`
dan dipakai semua request lain. Atur `{{base_url}}` bila server tidak di port 8000.

## Model Data

| Tabel | Fungsi |
|-------|--------|
| `users` | Akun login (role ADMIN/FINANCE) |
| `categories` | Kategori Pemasukan (`type=IN`) / Pengeluaran (`type=OUT`) |
| `clients` | Master klien |
| `projects` | Master proyek (opsional punya `client_id`) |
| `transactions` | **INTI**: catatan uang masuk/keluar (`type` IN/OUT) |

Saldo = `SUM(amount WHERE type=IN) − SUM(amount WHERE type=OUT)`.

## Autentikasi

Semua endpoint (kecuali `/login`) butuh header:
```
Authorization: Bearer <token>
Accept: application/json
```

| Method | Endpoint | Keterangan |
|--------|----------|-----------|
| POST | `/api/login` | `{email, password}` → token |
| GET | `/api/me` | Data user aktif |
| POST | `/api/logout` | Hapus token aktif |

## Endpoint Utama

### Transaksi (Pemasukan & Pengeluaran)
| Method | Endpoint | Keterangan |
|--------|----------|-----------|
| GET | `/api/transactions` | Filter: `type`, `category_id`, `client_id`, `project_id`, `date_from`, `date_to`, `search`, `per_page` |
| POST | `/api/transactions` | Catat transaksi (nomor IN-/OUT- otomatis) |
| GET | `/api/transactions/{id}` | Detail |
| PUT/PATCH | `/api/transactions/{id}` | Ubah |
| DELETE | `/api/transactions/{id}` | Hapus |

Contoh body POST:
```json
{
  "type": "IN",
  "date": "2026-12-01",
  "amount": 30000000,
  "category_id": 1,
  "client_id": 1,
  "project_id": 1,
  "payment_method": "TRANSFER",
  "description": "DP proyek survei"
}
```
> Validasi: kategori `type` harus sama dengan transaksi `type`
> (transaksi IN wajib kategori IN, dst).

### Lampiran Bukti Dokumen (per transaksi)
File (JPG/PNG/WEBP/PDF, maks 5 MB) disimpan di disk privat `storage/app/private`;
tabel `transaction_attachments` hanya menyimpan metadata. Download lewat token.

| Method | Endpoint | Keterangan |
|--------|----------|-----------|
| GET | `/api/transactions/{id}/attachments` | Daftar bukti transaksi |
| POST | `/api/transactions/{id}/attachments` | Upload (multipart, field `file`) |
| GET | `/api/transactions/{id}/attachments/{aid}/download` | Unduh file |
| DELETE | `/api/transactions/{id}/attachments/{aid}` | Hapus (file fisik ikut terhapus) |

> Menghapus transaksi otomatis menghapus semua lampiran beserta file fisiknya.
> Detail transaksi (`GET /api/transactions/{id}`) menyertakan daftar `attachments`,
> dan daftar transaksi menyertakan `attachments_count`.

Contoh upload:
```bash
curl -X POST http://127.0.0.1:8000/api/transactions/1/attachments \
  -H "Authorization: Bearer <token>" -H "Accept: application/json" \
  -F "file=@nota.pdf"
```

### Master Data
`GET/POST/GET{id}/PUT/DELETE` untuk:
- `/api/categories` — filter `type`, `active`, `search`
- `/api/clients` — filter `search`, `type`, `active` (kode otomatis `CLT-0001`)
- `/api/projects` — filter `search`, `status`, `client_id` (kode otomatis `PRJ-2026-0001`)

### Laporan
| Endpoint | Keterangan |
|----------|-----------|
| `GET /api/reports/summary` | Total masuk, keluar, selisih, saldo berjalan |
| `GET /api/reports/by-category` | Rekap per kategori (laba rugi sederhana) |
| `GET /api/reports/by-project` | Rekap masuk/keluar per proyek |
| `GET /api/reports/monthly?year=2026` | Arus kas 12 bulan |

Semua laporan menerima `date_from` & `date_to` (opsional).

## Yang SENGAJA tidak diimplementasikan (ada di sistem finance lama)
Jurnal double-entry, Chart of Accounts, Buku Besar, Neraca, Faktur ber-PPN/PPh,
RAB, fitur AI. Semua masih utuh di branch `finance/original` bila nanti diperlukan.
