# PRD — Sistem Finance Hidrosurvey.id

> Dokumen kebutuhan produk (Product Requirements Document) untuk pengembangan
> Sistem Finance internal Hidrosurvey.id.
> **Audiens:** tim pengembang & divisi finance.
> **Status:** Draft v1 · **Per tanggal:** 2026-12-20
>
> Versi interaktif (dengan diagram) tersedia di Claude Doc:
> https://claude.ai/artifact/CaACVwEyZT3D7pPHre2Yh5

---

## 1. Ringkasan & Tujuan

Sistem Finance Hidrosurvey.id adalah aplikasi web internal untuk mencatat pemasukan
dan pengeluaran perusahaan secara terpusat, dengan bukti dokumen, dan menyajikannya
sebagai dashboard serta laporan. Model yang dipakai adalah **buku kas sederhana**
(mencatat uang masuk dan keluar) — bukan akuntansi jurnal berpasangan — agar mudah
dipakai divisi finance sehari-hari.

**Tujuan:**

1. Setiap transaksi kas tercatat lengkap: punya nomor unik, kategori, tanggal,
   nominal, dan bukti dokumen (nota/kwitansi).
2. Divisi finance bisa melihat posisi kas perusahaan (masuk, keluar, saldo) secara
   real-time lewat dashboard, tanpa rekap manual.
3. Laporan keuangan per periode/kategori/proyek bisa dibuat dalam hitungan detik,
   siap diekspor.
4. Akses sistem dibatasi hanya untuk pegawai yang emailnya sudah didaftarkan admin.

---

## 2. Lingkup Rilis

Rilis ini fokus pada pencatatan kas dan pelaporannya. Fitur akuntansi lanjutan sengaja
ditunda agar sistem cepat dipakai.

**Termasuk (In-scope):**

- Login dengan email terdaftar
- Dashboard (statistik angka, grafik, riwayat tabel)
- Pencatatan Pemasukan (dengan bukti dokumen)
- Pencatatan Pengeluaran (dengan bukti dokumen)
- Laporan Keuangan Perusahaan
- Invoice (modul baru)
- Master data Klien
- Master data Proyek (pendukung, untuk mengaitkan transaksi/invoice ke proyek)

**Tidak termasuk (Out-of-scope) untuk rilis ini:**

- Jurnal akuntansi berpasangan (double-entry) & buku besar
- Chart of Accounts 67 akun
- Perhitungan & pelaporan pajak otomatis (PPN, PPh)
- Neraca (Balance Sheet) & Neraca Saldo
- Rencana Anggaran Biaya (RAB)

> Catatan: fitur Out-of-scope sudah ada di sistem Flask lama milik tim finance dan
> tetap tersimpan utuh sebagai referensi (branch `finance/original`, tag
> `finance-awal`); bisa diangkat jadi fase lanjutan bila dibutuhkan.

---

## 3. Peran Pengguna & Autentikasi

Sistem hanya bisa diakses pegawai yang emailnya sudah didaftarkan admin. Tidak ada
pendaftaran mandiri (self-register).

**Peran:**

| Peran   | Hak akses |
| ------- | --------- |
| ADMIN   | Mengelola akun pengguna (daftarkan/nonaktifkan email), semua fitur finance |
| FINANCE | Mencatat transaksi, invoice, klien; melihat dashboard & laporan |

**User story**

- Sebagai pegawai finance, saya login memakai email kantor saya yang sudah
  didaftarkan, agar bisa masuk ke sistem.
- Sebagai admin, saya mendaftarkan email pegawai baru, agar hanya orang yang berhak
  yang bisa masuk.

**Kriteria penerimaan**

- [ ] Login memakai email + password; email yang belum terdaftar ditolak dengan pesan jelas.
- [ ] Tidak ada halaman/endpoint untuk registrasi mandiri.
- [ ] Password disimpan dalam bentuk hash (tidak pernah plain text).
- [ ] Setelah login, sistem memberi token; token dipakai untuk semua request berikutnya.
- [ ] Logout mencabut token yang sedang dipakai.
- [ ] Akun bisa dinonaktifkan admin tanpa dihapus (riwayat transaksinya tetap utuh).

---

## 4. Dashboard

Halaman pertama setelah login, menampilkan posisi kas dalam tiga lapis: angka ringkas,
grafik, dan tabel riwayat.

**Statistik angka (KPI):**

| Kartu             | Isi |
| ----------------- | --- |
| Total Pemasukan   | Jumlah uang masuk periode berjalan + perbandingan vs periode lalu |
| Total Pengeluaran | Jumlah uang keluar periode berjalan + perbandingan |
| Saldo Kas         | Akumulasi pemasukan − pengeluaran |
| Selisih Bulan Ini | Pemasukan − pengeluaran bulan berjalan |

**Statistik visual (grafik):**

- Grafik batang arus kas 12 bulan (pemasukan vs pengeluaran).
- Grafik lingkaran pendapatan per layanan.
- Grafik lingkaran proporsi pemasukan vs pengeluaran.

**Riwayat tabel:**

- Tabel transaksi terbaru (nomor, tanggal, tipe, kategori/pihak, metode, bukti, jumlah).

**Kriteria penerimaan**

- [ ] Semua angka dihitung dari data transaksi yang tersimpan (bukan nilai statis).
- [ ] KPI bisa difilter per periode (bulan/tahun).
- [ ] Grafik memberi identitas lewat label/legenda, tidak hanya warna (ramah buta warna).
- [ ] Tabel riwayat bisa diklik menuju detail transaksi.

---

## 5. Pencatatan Pemasukan

Mencatat setiap uang masuk (pembayaran klien, DP proyek, pendapatan jasa) beserta
bukti dokumennya.

**Field form:**

| Field         | Wajib | Keterangan |
| ------------- | ----- | ---------- |
| Tanggal       | ya    | Tanggal transaksi |
| Kategori      | ya    | Kategori pemasukan (mis. Jasa Survei Hidrogeologi) |
| Nominal       | ya    | Nilai dalam Rupiah |
| Metode bayar  | ya    | TRANSFER / TUNAI / QRIS / LAINNYA |
| Klien         | tidak | Kaitkan ke klien |
| Proyek        | tidak | Kaitkan ke proyek |
| Keterangan    | tidak | Deskripsi bebas |
| Bukti dokumen | tidak | Lampiran JPG/PNG/PDF, maks 5 MB |

**Kriteria penerimaan**

- [ ] Nomor transaksi dibuat otomatis berurutan, format `IN-2026-0001`.
- [ ] Kategori yang dipilih harus bertipe pemasukan.
- [ ] Bisa melampirkan satu atau lebih file bukti; file bisa diunduh kembali.
- [ ] Lampiran hanya menerima JPG, PNG, WEBP, PDF, maksimal 5 MB per file.
- [ ] Sistem mencatat siapa yang menginput (audit `created_by`).
- [ ] Menghapus transaksi ikut menghapus file lampirannya.

---

## 6. Pencatatan Pengeluaran

Mencatat setiap uang keluar (biaya operasional, sewa alat, honor tenaga ahli, dll)
beserta bukti dokumennya. Alur dan field-nya mirip pemasukan, hanya tipenya berbeda.

**Field form:** sama dengan Pencatatan Pemasukan, dengan daftar **Kategori** bertipe
pengeluaran. Tiap kategori punya **kode unik** untuk membedakan jenisnya (mis.
`EXP-SEWA-ALAT`, `EXP-GAJI`, `EXP-TENAGA-AHLI`) — lihat §10.

**Kriteria penerimaan**

- [ ] Nomor transaksi dibuat otomatis berurutan, format `OUT-2026-0001`.
- [ ] Kategori yang dipilih harus bertipe pengeluaran.
- [ ] Jenis pengeluaran jelas dari kode kategori (sewa alat, gaji, jasa, dll).
- [ ] Bisa melampirkan bukti (nota/kwitansi) dengan aturan file yang sama (JPG/PNG/WEBP/PDF, maks 5 MB).
- [ ] Pengeluaran langsung mengurangi Saldo Kas di dashboard & laporan.
- [ ] Sistem mencatat penginput (audit `created_by`).

---

## 7. Laporan Keuangan

Menyajikan rekap kas dari data transaksi, siap dibaca pimpinan dan diekspor.

**Jenis laporan:**

| Laporan           | Isi |
| ----------------- | --- |
| Ringkasan Periode | Total masuk, keluar, selisih, saldo untuk rentang tanggal |
| Per Kategori      | Laba rugi sederhana: total per kategori masuk & keluar |
| Per Proyek        | Pemasukan & pengeluaran tiap proyek |
| Arus Kas Bulanan  | Tren 12 bulan masuk vs keluar |

**Kriteria penerimaan**

- [ ] Semua laporan bisa difilter rentang tanggal (dari–sampai).
- [ ] Angka cocok dengan total transaksi pada periode yang sama.
- [ ] Laporan bisa diekspor (mis. PDF/Excel) untuk dibagikan.
- [ ] Format Rupiah mengikuti standar Indonesia (1.500.000,00).

---

## 8. Invoice

Membuat tagihan (faktur) untuk klien atas jasa/proyek, lalu melacak statusnya sampai
dibayar. **Modul baru:** belum ada di REST API buku kas saat ini, perlu dibangun di
fase ini.

**Isi invoice:**

- Header: nomor invoice otomatis, klien, proyek (opsional), tanggal terbit, jatuh tempo.
- Item baris: deskripsi, kuantitas, harga satuan, subtotal.
- Total tagihan.
- Status: DRAFT / TERKIRIM / DIBAYAR / BATAL.

**User story**

- Sebagai finance, saya membuat invoice untuk klien dari data proyek, agar bisa
  menagih pembayaran.
- Sebagai finance, saya menandai invoice "Dibayar" saat pelunasan masuk, agar status
  tagihan selalu akurat.

**Kriteria penerimaan**

- [ ] Nomor invoice dibuat otomatis berurutan (mis. `INV-2026-0001`).
- [ ] Satu invoice punya banyak item baris; total dihitung otomatis.
- [ ] Status invoice bisa diubah dan terlihat di daftar.
- [ ] Invoice bisa dicetak/diekspor PDF untuk dikirim ke klien.
- [ ] Saat invoice dibayar, dapat dicatat sebagai pemasukan terkait (keputusan
      integrasi dibahas di fase desain).

> **Keputusan terbuka:** apakah pelunasan invoice otomatis membuat transaksi
> Pemasukan, atau dicatat manual. Perlu disepakati finance sebelum pembangunan.

---

## 9. Klien

Master data klien yang dipakai ulang di transaksi pemasukan dan invoice, agar data
tidak diketik berulang.

**Field:**

| Field   | Wajib | Keterangan |
| ------- | ----- | ---------- |
| Kode    | ya    | Dibuat otomatis, unik (mis. `CLT-0001`) |
| Nama    | ya    | Nama klien/perusahaan |
| Tipe    | ya    | INDIVIDU / KORPORAT / PEMERINTAH |
| Kontak  | tidak | Nama PIC, telepon, email |
| NPWP    | tidak | Untuk keperluan invoice |
| Catatan | tidak | Keterangan bebas |

**Kriteria penerimaan**

- [ ] Klien bisa ditambah, diubah, dinonaktifkan (tidak dihapus bila sudah dipakai transaksi).
- [ ] Kode klien unik dan tidak bisa dobel.
- [ ] Daftar klien bisa dicari dan difilter per tipe.
- [ ] Klien yang nonaktif tidak muncul di pilihan transaksi baru, tapi riwayatnya tetap utuh.

---

## 10. Model Data & API

Data berpusat pada satu tabel `transactions` (uang masuk/keluar) yang didukung tabel
master. Tabel inti: `users`, `categories`, `clients`, `projects`, `transactions`,
`transaction_attachments`, dan `invoices` (baru). Detail kolom lengkap ada di
`laravel-api/erd.dbml` (dbdiagram.io).

Tabel `categories` punya kolom **`code`** (unik) sebagai identitas stabil tiap jenis,
tidak bergantung pada nama. Pemasukan diawali `INC-`, pengeluaran diawali `EXP-`,
misalnya:

| Kode             | Kategori (pengeluaran) |
| ---------------- | ---------------------- |
| `EXP-SEWA-ALAT`  | Biaya Sewa Peralatan |
| `EXP-GAJI`       | Beban Gaji & Tunjangan Tim |
| `EXP-TENAGA-AHLI`| Biaya Tenaga Ahli & Surveyor |
| `EXP-TRANSPORT`  | Biaya Transportasi & Akomodasi Lapangan |
| `EXP-LAB`        | Biaya Laboratorium & Analisis |

### Relasi antar tabel

Panah menunjuk ke sisi "banyak" (satu master → banyak baris):

| Dari (satu)    | Ke (banyak)              | Keterangan |
| -------------- | ------------------------ | ---------- |
| `categories`   | `transactions`           | Kategori transaksi (tipe IN/OUT) |
| `users`        | `transactions`           | Penginput (`created_by`) |
| `clients`      | `transactions`           | Klien transaksi (opsional) |
| `clients`      | `projects`               | Pemilik proyek |
| `clients`      | `invoices`               | Klien tertagih (modul baru) |
| `projects`     | `transactions`           | Proyek transaksi (opsional) |
| `projects`     | `invoices`               | Proyek tertagih (modul baru) |
| `transactions` | `transaction_attachments`| Bukti dokumen per transaksi |

### Endpoint REST (sudah tersedia di Laravel API)

Modul pemasukan, pengeluaran, laporan, klien, dan proyek sudah terimplementasi.
Invoice belum.

| Area          | Endpoint |
| ------------- | -------- |
| Auth          | `POST /api/login`, `GET /api/me`, `POST /api/logout` |
| Kategori      | `GET/POST /api/categories`, `GET/PUT/DELETE /api/categories/{id}` |
| Klien         | `GET/POST /api/clients`, `GET/PUT/DELETE /api/clients/{id}` |
| Proyek        | `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` |
| Transaksi     | `GET/POST /api/transactions` (filter tipe, kategori, klien, proyek, tanggal, cari), `GET/PUT/DELETE /api/transactions/{id}` |
| Bukti dokumen | `GET/POST /api/transactions/{trx}/attachments`, `GET .../{id}/download`, `DELETE .../{id}` |
| Laporan       | `GET /api/reports/summary`, `/by-category`, `/by-project`, `/monthly` |
| Invoice       | *(belum ada — dibangun di fase Invoice)* |

---

## 11. Kebutuhan Non-Fungsional

- **Keamanan:** autentikasi berbasis token (Laravel Sanctum); password di-hash; file
  bukti disimpan di storage privat (tidak bisa diakses tanpa login).
- **Audit:** setiap transaksi & invoice menyimpan siapa pembuatnya dan waktu dibuat.
- **Bahasa & format:** antarmuka Bahasa Indonesia; mata uang Rupiah (format
  1.500.000,00); tahun fiskal mulai Januari.
- **Batas file:** lampiran maks 5 MB per file; tipe JPG/PNG/WEBP/PDF.
- **Performa:** daftar transaksi mendukung filter & pencarian di sisi server; laporan
  periode tampil < 2 detik untuk data setahun.
- **Kompatibilitas:** REST API (JSON) agar bisa dipakai web app maupun mobile ke depan.
- **Integritas data:** kategori yang masih dipakai transaksi tidak bisa dihapus;
  klien/proyek cukup dinonaktifkan.

---

## 12. Fase Pengembangan

Fase 1 sudah berjalan sebagai REST API (buku kas). Fase 2 membangun antarmuka web
(dashboard, transaksi, laporan, klien). Fase 3 menambah modul Invoice beserta cetak
PDF dan integrasinya ke pemasukan.

| Fase | Status | Isi |
| ---- | ------ | --- |
| **Fase 1 · Fondasi API** | Selesai | Autentikasi token (Sanctum), Pemasukan & Pengeluaran, Upload bukti dokumen, Master Klien & Proyek, Laporan keuangan |
| **Fase 2 · Dashboard & UI** | Berikutnya | Halaman login, Dashboard (KPI, grafik, tabel), Halaman Transaksi, Halaman Laporan, Halaman Klien |
| **Fase 3 · Invoice** | Rencana | Modul Invoice, Item baris & status, Cetak/ekspor PDF, Integrasi ke Pemasukan |

---

*Dokumen ini disusun untuk tim pengembang & divisi finance Hidrosurvey.id.*
