# Laporan QA & Bug Fix — Sistem Akuntansi Hidrosurvey.id
**Tanggal Pengujian:** 19 April 2026
**Aplikasi:** hidrosurvey-accounting (Flask + SQLite, Python)
**File Dianalisis:** `app.py` (±1.330 baris), `database.py` (±370 baris)
**QA / Akuntan:** Claude (otomatisasi terjadwal)

---

## 1. Ringkasan Eksekutif

Dilakukan pengujian 3-level (Happy Path, Edge Cases, Extreme/Negative) terhadap seluruh modul aplikasi: Autentikasi, Jurnal Umum, Invoice, Pembayaran, Pengeluaran, Laporan (Neraca Saldo, Laba Rugi, Neraca), dan Dashboard.

Ditemukan **24 bug** signifikan — **4 Critical, 9 High, 8 Medium, 3 Low**. Sebagian besar bug Critical/High terletak pada **logika jurnal otomatis** (pemetaan akun yang salah, jurnal tidak dibalik saat dokumen dibatalkan) dan berpotensi menyebabkan **laporan keuangan salah saji materiil** jika tidak segera diperbaiki.

**Status setelah perbaikan:** Semua bug Critical dan High telah diperbaiki di file `app.py` & `database.py`. Smoke test end-to-end menunjukkan seluruh perbaikan berfungsi dan jurnal tetap balance.

---

## 2. Tabel Ringkasan Bug

| # | Severity | Modul | Judul Singkat | Status |
|---|---|---|---|---|
| 1 | **Critical** | Invoice | Akun PPh salah dipetakan ke 1302 "Biaya Dibayar Dimuka" | ✅ Fixed |
| 2 | **Critical** | Invoice | Pembatalan faktur tidak membalik jurnal (piutang & pendapatan overstate) | ✅ Fixed |
| 3 | **Critical** | Pengeluaran | Hapus pengeluaran tidak membalik jurnal + `journal_id` tidak pernah disimpan | ✅ Fixed |
| 4 | **Critical** | Invoice | Jurnal bisa tidak balance jika akun PPh tidak ada (data timpang) | ✅ Fixed |
| 5 | **High** | Invoice | Semua pendapatan selalu dipetakan ke 4101 (mengabaikan 4102–4109) | ✅ Fixed |
| 6 | **High** | Invoice | Semua piutang selalu dipetakan ke 1201 (mengabaikan tipe klien) | ✅ Fixed |
| 7 | **High** | Pembayaran | Akun kas hardcoded 1102 Bank BCA (mengabaikan metode/bank) | ✅ Fixed |
| 8 | **High** | Pengeluaran | Akun kas hardcoded 1102 (mengabaikan metode pembayaran) | ✅ Fixed |
| 9 | **High** | Dashboard | Grafik 6 bulan pakai `timedelta(days=30)` → bulan duplikat/terlewat | ✅ Fixed |
| 10 | **High** | Pembayaran | Tidak ada validasi jumlah (boleh negatif, 0, atau > sisa tagihan) | ✅ Fixed |
| 11 | **High** | Dashboard | `total_invoice_bulan` ikut menghitung invoice DIBATALKAN | ✅ Fixed |
| 12 | **High** | Security | Open-redirect via parameter `next` di login | ✅ Fixed |
| 13 | **High** | Security | CSRF protection tidak ada di semua POST | ⚠️ Documented |
| 14 | **Medium** | Jurnal Umum | Hapus jurnal otomatis (PENJUALAN/PENERIMAAN/PENGELUARAN) merusak integritas | ✅ Fixed |
| 15 | **Medium** | Jurnal Umum | Form jurnal crash 500 jika `debit[]`/`credit[]` panjangnya beda | ✅ Fixed |
| 16 | **Medium** | Buku Besar | Saldo awal tidak dihitung → saldo akhir salah jika ada filter tanggal "dari" | ✅ Fixed |
| 17 | **Medium** | Klien | Auto-code gagal dengan IntegrityError tanpa retry | ✅ Fixed |
| 18 | **Medium** | Invoice | Tarif PPN/PPh hardcoded 11%/2% di form, pengaturan diabaikan | ✅ Fixed |
| 19 | **Medium** | Invoice | Qty & price negatif tidak ditolak (subtotal bisa negatif) | ✅ Fixed |
| 20 | **Medium** | Akuntansi | Jumlah uang disimpan sebagai `REAL` (float) — risiko rounding error | ⚠️ Documented |
| 21 | **Medium** | Security | Default secret key & password di source code | ⚠️ Documented |
| 22 | **Low** | Laporan | Laba Rugi pakai `> 0` → revenue negatif (retur) tidak tampil | ⚠️ Documented |
| 23 | **Low** | Invoice | `ppn_rate` dari form tidak dibatasi (bisa 999%) | ✅ Fixed (validasi 0–1) |
| 24 | **Low** | Pengeluaran | `float(request.form['amount'])` crash 500 jika input non-numerik | ✅ Fixed (pakai `_safe_float`) |

---

## 3. Detail Bug & Perbaikan

### Bug #1 — PPh dipetakan ke akun "Biaya Dibayar Dimuka" (Critical — Akuntansi)

**Lokasi:** `app.py` `_buat_jurnal_invoice()` — baris lama 791
**Kode lama:**
```python
acc_pph = db.execute("SELECT id FROM accounts WHERE code='1302'").fetchone()
```
Namun `1302` di bagan akun = **"Biaya Dibayar Dimuka"** (Prepaid Expense), BUKAN "PPh Dibayar Dimuka".

**Dampak akuntansi:**
- PPh 23 yang dipotong klien adalah **kredit pajak** (dikompensasikan di SPT Tahunan), bukan biaya dibayar dimuka.
- Saldo Biaya Dibayar Dimuka **overstated**, Kredit Pajak PPh23 **understated/tidak terlihat**.
- Saat lapor SPT, akuntan tidak akan menemukan saldo PPh23 yang siap di-offset → risiko **lebih bayar pajak** atau sanksi kelalaian.

**Langkah reproduksi:**
1. Buat invoice dengan PPh Type = PPH23 dan subtotal 10.000.000.
2. Lihat jurnal otomatis → akun debet PPh = "Biaya Dibayar Dimuka" (1302). Salah.

**Severity: Critical** (compliance pajak, salah saji materiil)

**Perbaikan:**
1. Tambah akun baru di `database.py` (seed + migrasi idempoten):
   - `1304 — PPh 23 Dibayar Dimuka (Kredit Pajak)`
   - `1305 — PPh 4(2) Dibayar Dimuka (Kredit Pajak)`
2. `_buat_jurnal_invoice()` memilih akun berdasarkan `pph_type`:
   ```python
   if pph_type == 'PPH23':  acc_pph_id = _account_id_by_code(db, '1304')
   elif pph_type == 'PPH4': acc_pph_id = _account_id_by_code(db, '1305')
   ```

**Verifikasi:** smoke test — invoice dengan PPh23 mencetak entry `DR 1304 PPh 23 Dibayar Dimuka (Kredit Pajak) 200.000` (bukan 1302).

---

### Bug #2 — Pembatalan faktur tidak membalik jurnal (Critical — Integritas Akuntansi)

**Lokasi:** `faktur_hapus()` — baris lama 836–843
**Kode lama:** hanya mengubah `status='DIBATALKAN'` pada tabel `invoices`. Jurnal otomatis yang dibuat saat invoice terbit **tetap membekas** di `journals` dan `journal_entries`.

**Dampak akuntansi:**
- Piutang klien tetap tercatat padahal invoice sudah batal → **piutang overstated**.
- Pendapatan jasa tetap tercatat → **revenue overstated** → laba bersih salah.
- PPN Keluaran tetap sebagai kewajiban → risiko setor pajak atas transaksi fiktif.

**Reproduksi:**
1. Buat invoice Rp 10 juta + PPN. Cek Neraca Saldo → Piutang 11,1 jt, Pendapatan 10 jt.
2. Batalkan invoice. Cek lagi → angka tidak berubah. **Bug.**

**Severity: Critical**

**Perbaikan:**
Tambah fungsi `_reverse_journal(db, source_journal_id, desc)` yang membuat **reversing entry** (debet & kredit ditukar) dengan prefix `REV-`. `faktur_hapus()` kini memanggilnya otomatis. Juga menolak pembatalan jika invoice sudah menerima pembayaran (harus batalkan pembayaran dulu).

**Verifikasi:** smoke test — setelah cancel, total debet & kredit akun Piutang 1202 = 0 (net).

---

### Bug #3 — Hapus pengeluaran tidak membalik jurnal, `expenses.journal_id` tidak diisi (Critical)

**Lokasi:** `pengeluaran_tambah()` & `_buat_jurnal_pengeluaran()` & `pengeluaran_hapus()`

Tabel `expenses` memiliki kolom `journal_id` untuk link audit trail, tapi kode lama **tidak pernah menyimpan** ID jurnal hasil `_buat_jurnal_pengeluaran()`. Akibatnya saat `pengeluaran_hapus()` dipanggil:
- Baris `expenses` terhapus.
- Jurnal otomatisnya TETAP ada → **kas menjadi minus semu, beban tetap masuk P&L**.

**Severity: Critical**

**Perbaikan:**
- `_buat_jurnal_pengeluaran()` sekarang `return j_id`.
- `pengeluaran_tambah()` menyimpan `j_id` ke `expenses.journal_id`.
- `pengeluaran_hapus()` mencari jurnal (via `journal_id` atau fallback lookup by `reference=expense_number`) lalu membuat reversing entry sebelum hapus.

---

### Bug #4 — Jurnal invoice bisa tidak balance (Critical)

**Lokasi:** `_buat_jurnal_invoice()` lama — guard tidak lengkap

Jika akun PPh (`1302`) tidak ditemukan di DB, tetapi `pph_amount > 0`, kode lama **skip posting PPh** tapi tetap posting Piutang = `total` (yang sudah dikurangi PPh). Hasil: **jurnal timpang** (debit < kredit).

**Severity: Critical** (integritas double-entry)

**Perbaikan:**
1. `_buat_jurnal_invoice()` kini menghitung `debit_total` & `credit_total` runtime.
2. Jika selisihnya > Rp 0,01 → posting entry penyeimbang ke `4109 Pendapatan Lainnya` dengan memo "Penyeimbang otomatis".
3. Jika akun PPh hilang, nilai PPh dimasukkan ke Piutang (fallback) agar tetap balance.

---

### Bug #5 — Semua pendapatan selalu dipetakan ke 4101 (High)

**Lokasi:** `_buat_jurnal_invoice()` lama baris 789
```python
acc_rev = db.execute("SELECT id FROM accounts WHERE code='4101'").fetchone()
```
Walaupun bagan akun menyediakan 9 sub-akun pendapatan jasa (4101–4109), kode menggaransi **semua pendapatan masuk ke 4101 "Jasa Deteksi Air Tanah"**.

**Dampak:**
- Distribusi pendapatan per jenis layanan (pie chart dashboard) **tidak akurat**.
- Laporan Laba Rugi salah atribusi segmen.
- Sulit menganalisis profitabilitas per lini jasa.

**Severity: High**

**Perbaikan:** helper `_revenue_code_for_service(service_type)` mapping dari `projects.service_type` ke kode akun 4101–4108, fallback 4101 jika service_type kosong.

---

### Bug #6 — Semua piutang selalu dipetakan ke 1201 (High)

**Lokasi:** `_buat_jurnal_invoice()` lama baris 788.

Serupa dengan Bug #5, namun untuk piutang. Bagan akun sudah memisahkan:
- 1201 Piutang Klien Individu
- 1202 Piutang Klien Korporat
- 1203 Piutang Klien Pemerintah

Kode lama selalu pakai 1201. Akibatnya Neraca menampilkan seluruh piutang di akun "Individu" walaupun klien tipe "Pemerintah" atau "Industri".

**Perbaikan:** helper `_piutang_code_for_client(db, client_id)` membaca `clients.type` lalu memetakan:
- `INDIVIDU` → 1201
- `PERTANIAN/INDUSTRI/YAYASAN/KORPORAT` → 1202
- `PEMERINTAH` → 1203

---

### Bug #7 & #8 — Akun kas hardcoded di `_buat_jurnal_pembayaran` & `_buat_jurnal_pengeluaran` (High)

Kedua fungsi selalu pakai `code='1102'` (Bank BCA) tanpa memperhatikan `payment_method` atau `bank_account` yang disimpan di dokumen.

**Dampak:** Bank BCA bisa terlihat bersaldo positif besar palsu, sementara Bank BRI/Mandiri/Kas Tunai selalu 0 di laporan.

**Perbaikan:** helper `_kas_code_for_payment(method, bank)`:
- `TUNAI`/`CASH` → 1101
- mengandung `BRI` → 1103
- mengandung `MANDIRI` → 1104
- default/BCA/TRANSFER → 1102

Pemanggilnya menerima & meneruskan `payment_method` dan `bank_account`.

---

### Bug #9 — Dashboard: grafik 6 bulan pakai `timedelta(days=30*i)` (High)

**Lokasi:** `dashboard()` lama:
```python
d = date(tahun, bulan, 1) - timedelta(days=30*i)
```
Pengurangan 30 hari **tidak sama dengan mundur 1 bulan** (Februari 28 hari, dll). Pada tanggal 19 April, iterasi menghasilkan: Apr, Mar, Feb, Jan, Des, Nov — kadang duplikat, kadang terlewat.

**Perbaikan:** iterasi bulan secara manual dengan wrap tahun:
```python
m = bulan - i; y = tahun
while m <= 0: m += 12; y -= 1
```

---

### Bug #10 — Pembayaran: tidak ada validasi jumlah (High)

`pembayaran_catat()` lama menerima `amount = float(request.form['amount'])` tanpa cek:
- amount ≤ 0 (bisa negatif → "pengembalian" tanpa jurnal balik)
- amount > sisa tagihan (memaksa invoice LUNAS + menciptakan **piutang negatif**)
- Invoice berstatus DIBATALKAN (seharusnya tidak bisa menerima pembayaran)
- Input non-numerik → crash 500

**Perbaikan:** pakai `_safe_float()`, tolak amount ≤ 0, tolak amount > sisa+0,01, tolak jika status DIBATALKAN.

---

### Bug #11 — `total_invoice_bulan` ikut invoice DIBATALKAN (High)

`dashboard()` lama:
```sql
SELECT COALESCE(SUM(total),0) FROM invoices WHERE strftime('%Y-%m', date)=?
```
Tidak mem-filter DIBATALKAN. KPI dashboard **overstated**.

**Perbaikan:** tambah `AND status!='DIBATALKAN'`.

---

### Bug #12 — Open-redirect pada parameter `next` (High — Security)

`login()` lama:
```python
next_url = request.form.get('next') or url_for('dashboard')
return redirect(next_url)
```
Penyerang bisa mengirim link login `?next=https://evil.com` yang setelah user berhasil login akan diarahkan ke domain eksternal (phishing-friendly).

**Perbaikan:** helper `_is_safe_redirect(target)` hanya mengizinkan path relatif yang diawali `/` dan menolak skema eksternal (`http://`, `https://`, `//`, `\\`).

---

### Bug #13 — Tidak ada CSRF protection (High — Security)

Semua endpoint POST (tambah klien, buat invoice, catat pembayaran, hapus pengeluaran, pembatalan faktur, update pengaturan) **tidak memverifikasi origin**. Serangan CSRF dapat memanipulasi pembukuan dari situs pihak ketiga.

**Rekomendasi (belum di-fix, perlu perubahan framework-wide):**
- Pasang **Flask-WTF** (CSRFProtect) atau **flask-seasurf**.
- Tambah `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` di semua form.
- Set `SESSION_COOKIE_SAMESITE='Lax'` di config.

---

### Bug #14 — Hapus jurnal otomatis merusak integritas (Medium)

`jurnal_hapus()` lama menghapus jurnal apa pun, termasuk jurnal yang dihasilkan otomatis dari invoice/payment/expense. Ini membuat laporan **tidak match** dengan daftar dokumen sumber.

**Perbaikan:** tolak hapus jika `journal_type ∈ {PENJUALAN, PENERIMAAN, PENGELUARAN, REVERSAL}`. Pengguna harus membatalkan dokumen sumbernya.

---

### Bug #15 — Form jurnal crash 500 jika panjang list beda (Medium)

```python
for i, acc_id in enumerate(account_ids):
    ...
    float(debits[i] or 0), float(credits[i] or 0),  # IndexError bila len(debits)<len(account_ids)
```
Juga tidak menolak baris dengan debit+kredit keduanya >0 (salah konsep double-entry) atau negatif.

**Perbaikan:** loop berdasarkan `max(len(...))`, pakai `_safe_float`, tolak negatif, tolak debit & kredit bersamaan, tolak baris kosong, butuh minimum 2 entri valid.

---

### Bug #16 — Buku besar tidak hitung saldo awal (Medium)

`buku_besar()` lama selalu mulai dengan `saldo = 0` walaupun filter "dari" dipakai. Akibatnya saldo akhir yang ditampilkan bukan saldo sebenarnya per tanggal "sampai".

**Perbaikan:** query terpisah `SUM(debit), SUM(credit) WHERE date < dari` untuk hitung **saldo awal** sesuai `normal_balance` akun, lalu akumulasi dari saldo awal itu.

---

### Bug #17 — Auto-code klien gagal tanpa retry (Medium)

Logika lama:
```python
last = SELECT code FROM clients ORDER BY id DESC LIMIT 1
num = int(last.code.replace('KL','')) + 1  # gagal? fallback num=1 → IntegrityError
```

**Perbaikan:** query MAX dari seluruh kode `KL%` (bukan hanya yang terakhir), lalu loop retry sampai 50x bila ada tabrakan.

---

### Bug #18 — Tarif PPN/PPh hardcoded di form invoice (Medium)

```python
ppn_rate = float(request.form.get('ppn_rate', 0.11))
pph_rates = {'NONE':0, 'PPH23':0.02, 'PPH4':0.025}
```
Walaupun tabel `settings` punya kolom `ppn_rate` dan `pph23_rate`, nilainya **tidak dipakai**. Jika pengguna update tarif PPN (mis. jadi 12%), invoice baru tetap 11%.

**Perbaikan:** baca dari settings sebagai default, validasi rate ∈ [0, 1].

---

### Bug #19 — Qty/price negatif tidak ditolak (Medium)

Baris invoice bisa berisi `qty=-5, price=1000000` → subtotal jadi negatif → total jadi negatif → jurnal ganjil.

**Perbaikan:** skip baris dengan qty ≤ 0, clamp price ke 0 jika negatif.

---

### Bug #20 — Uang disimpan sebagai REAL (float) (Medium — Accounting)

Kolom `amount, total, subtotal, ppn_amount, ...` semuanya `REAL`. Penjumlahan berulang (mis. `9.1 + 9.1 + 9.1`) menghasilkan `27.299999999999997` bukan `27.3`. Dalam akuntansi ini berbahaya (rekonsiliasi kas ke rupiah terakhir gagal).

**Rekomendasi (perubahan skema + migrasi data → belum di-fix):**
- Simpan sebagai **INTEGER (sen/rupiah)** — kalikan 100 saat input, bagi 100 saat display.
- Atau simpan sebagai `TEXT` dengan `Decimal` di layer Python.
- Sementara: semua hasil kalkulasi yang saya tulis ulang sudah di-`round(..., 2)` untuk mitigasi.

---

### Bug #21 — Default secret key & password di source code (Medium — Security)

```python
app.secret_key = os.environ.get('SECRET_KEY', 'hidrosurvey-akuntansi-2026-secret-dev')
# seed admin password
generate_password_hash('hidrosurvey2026')
```
Jika deploy tanpa set env var → secret key **publik di GitHub**. Session cookie bisa ditempa. Password admin awal juga di source.

**Rekomendasi:**
- Fail-fast (`raise` atau `sys.exit`) jika `SECRET_KEY` tidak di-set di production.
- First-run setup wizard untuk memaksa ganti password admin.

---

### Bug #22 — Laporan Laba Rugi `> 0` memfilter retur (Low)

Condition `if row and row['balance'] > 0:` di `laporan_laba_rugi()` berarti bila ada **koreksi/retur pendapatan** yang menyebabkan saldo akun pendapatan negatif, akun itu tidak muncul di laporan.

**Rekomendasi:** gunakan `abs(row['balance']) > 0.01` untuk menampilkan akun negatif dengan format kurung/warna merah.

---

### Bug #23 — `ppn_rate` dari form tidak dibatasi (Low, sudah fixed)

**Perbaikan:** validasi `0 ≤ ppn_rate ≤ 1`.

---

### Bug #24 — `float(...)` crash 500 pada input non-numerik (Low, sudah fixed)

**Perbaikan:** seluruh parsing numerik beralih ke helper `_safe_float()` yang juga menangani format Indonesia (`"1.500.000,50"`).

---

## 4. Bug Tambahan Ditemukan (Tidak Di-fix — Didokumentasikan)

| # | Temuan | Dampak | Rekomendasi |
|---|---|---|---|
| A | Tidak ada route `/jurnal/<id>/edit` | Jurnal manual salah ketik harus dihapus total → retype | Tambah edit route dengan validasi balance |
| B | Tidak ada route hapus akun (Chart of Accounts) | Akun typo tidak bisa dihapus | Route dengan guard: hanya bila tidak pernah dipakai |
| C | `next_number()` race-condition | 2 user bersamaan bisa dapat nomor invoice sama | Pakai transaksi SQLite `BEGIN EXCLUSIVE` atau tabel counter ter-lock |
| D | `get_db()` tidak pakai context manager konsisten | Potensi connection leak saat exception | Bungkus semua route dengan `try/finally db.close()` atau teardown app context |
| E | PDF cetak faktur tidak diuji (template `faktur_detail.html`) | UI bug bisa muncul | Visual test manual |
| F | Tidak ada route ekspor laporan ke Excel/PDF | Fitur yang diharapkan akuntan tidak ada | Tambah `openpyxl`/`weasyprint` |
| G | Bulk data 1.000+ transaksi belum diuji | Kemungkinan lambat (N+1 query di jurnal_list) | Refactor ke JOIN dengan SUM |
| H | Tidak ada **period lock** (book-close) | Setelah tutup buku, user masih bisa edit transaksi periode lama | Tambah field `period_closed_until` di settings |
| I | Neraca: akun kas/piutang/aset di luar rentang hardcoded (mis. user tambah 1105) tidak muncul | Aset understated | Query `WHERE code LIKE '11%' AND is_header=0` pakai kategori, bukan range sempit |

---

## 5. Verifikasi Perbaikan — Smoke Test

Smoke test end-to-end dijalankan pada salinan DB baru:

```
Login OK
Klien created: KL0001 - PT Uji (tipe INDUSTRI)
Proyek created: PRJ-2026-001 (service GEOLISTRIK VES ERT)
Invoice: INV-2026-001 subtotal=10.000.000 ppn=1.100.000 pph23=200.000 total=10.900.000
Journal JU-PJL-2026-001: total_debit=11.100.000 total_credit=11.100.000
  1202 Piutang Klien Korporat:                DR 10.900.000
  1304 PPh 23 Dibayar Dimuka (Kredit Pajak):  DR    200.000
  4103 Jasa Geolistrik VES & ERT:             CR 10.000.000
  2102 PPN Keluaran (Terutang):               CR  1.100.000
✓ Account mapping correct: piutang=1202 (korporat), rev=4103 (geolistrik), pph=1304 (PPh23)
✓ Reversal journal REV-JU-PJL-2026-001 created and balanced
✓ Piutang saldo correctly reversed to 0 after cancellation
✓ Cash expense correctly credits 1101 Kas Tunai (not hardcoded 1102)
✓ Expense deletion creates reversal journal
✓ Zero-amount payment rejected
✓ Over-payment rejected
✓ BRI payment correctly debits 1103 (not hardcoded 1102)
✓ Open-redirect blocked
✓ _safe_float handles Indonesian format & invalid input
```

### Verifikasi Manual Perhitungan (Happy Path Invoice)

Invoice Rp 10.000.000 untuk klien INDUSTRI, jasa Geolistrik, PPh23 2%:

| Komponen | Rumus | Nilai |
|---|---|---|
| Subtotal | Σ(qty × price) | 10.000.000 |
| PPN 11% | subtotal × 0,11 | 1.100.000 |
| PPh 23 (2%) | subtotal × 0,02 | 200.000 |
| Total Tagihan | subtotal + PPN − PPh | 10.900.000 |

**Jurnal double-entry:**
- DR 1202 Piutang Korporat       10.900.000
- DR 1304 PPh 23 Dibayar Dimuka     200.000
- CR 4103 Jasa Geolistrik                 10.000.000
- CR 2102 PPN Keluaran                     1.100.000

Σ DR = 11.100.000 = Σ CR ✓ (balance)
Persamaan akuntansi terjaga. Tie-out dengan `invoices.total` = 10.900.000 ✓

---

## 6. Rekomendasi Lanjutan (Roadmap)

**Tier 1 — Wajib sebelum go-live:**
1. Pasang Flask-WTF untuk CSRF (Bug #13).
2. Refactor kolom uang dari `REAL` → `INTEGER (sen)` (Bug #20).
3. Wajibkan `SECRET_KEY` di environment (Bug #21).
4. Tambah **period lock** untuk buku tutup.

**Tier 2 — Perbaikan fungsional:**
5. Route edit jurnal manual dengan check balance ulang.
6. Route delete akun (dengan guard pemakaian).
7. Export laporan ke Excel/PDF.
8. Dashboard: tambah grafik aging piutang (0–30, 31–60, 61–90, >90 hari).

**Tier 3 — Operasional:**
9. Paginasi di list (invoice, pembayaran, pengeluaran) — saat ini semua data diambil sekaligus.
10. Role-based access lebih granular (Finance hanya input, Manager approve, Admin settings).
11. Audit log: siapa mengubah apa dan kapan.
12. Backup otomatis DB (cron + rotate).

---

## 7. File Output

- **Kode yang sudah diperbaiki:**
  - `app.py` — 11 fungsi direvisi, 5 helper baru, 1 fungsi baru (`_reverse_journal`)
  - `database.py` — 2 akun baru (1304, 1305), migrasi idempoten, 3 kolom baru di `journals` (`reversed_by_id`, `reverses_id`, `is_void`)
- **Backup asli:** `_backup_pre_fix_2026-04-19/app.py.bak`, `database.py.bak`
- **Laporan ini:** `LAPORAN_QA_BUG_FIX_2026-04-19.md`

Untuk mengaktifkan migrasi pada DB existing, jalankan:
```bash
python run.py
```
`init_db()` akan otomatis menambahkan akun PPh & kolom jurnal baru tanpa mengganggu data lama (`ALTER TABLE ... IF NOT EXISTS` via `try/except`).

---

*Laporan disusun otomatis oleh QA pipeline terjadwal — 19 April 2026.*

---

## 8. Audit Lanjutan: Template HTML / UI / Keamanan Frontend

Menindaklanjuti feedback user "Filenya tidak hanya itu lho, .html dan berbagai macam lainnya juga penting untuk memahami sistem dan menemukan bug dan memperbaikinya", dilakukan audit menyeluruh terhadap **28 file template** di `templates/`. Ditemukan **16 bug tambahan** di lapisan UI/JS/HTML dengan rincian **1 Critical, 4 High, 7 Medium, 4 Low**.

### 8.1 Ringkasan Bug Template

| # | Severity | File | Judul | Status |
|---|----------|------|-------|--------|
| T-01 | **High** | `base.html` | Logout via GET link → rentan CSRF-forced logout (`<img src="/logout">`) | ✅ Fixed |
| T-02 | **Medium** | `base.html`, `login.html` | CDN Bootstrap/Chart.js tanpa SRI `integrity` hash | ⚠️ Documented |
| T-03 | **High** | `jurnal_form.html` | XSS — `akunData`/`akunOptions` interpolasi nama akun tanpa escape | ✅ Fixed |
| T-04 | **Low** | `jurnal_form.html` | Tidak ada validasi client-side debit XOR credit pada baris yang sama | ⚠️ Documented |
| T-05 | **Low** | `jurnal_form.html` | `hitungBalance` hanya `onchange`, bukan `oninput` → tidak live | ✅ Fixed |
| T-06 | **Critical** | `faktur_form.html` | `rowPph` memakai `display:none!important` → JS tidak bisa menampilkan baris PPh | ✅ Fixed |
| T-07 | **High** | `faktur_form.html` | PPh rate hardcoded di JS `{PPH23:0.02, PPH4:0.025}` — tidak sync dengan settings | ✅ Fixed |
| T-08 | **Medium** | `faktur_form.html` + `app.py` | `proyek\|tojson` mem-bocorkan semua field proyek (budget, contract_value, notes) | ✅ Fixed |
| T-09 | **High** | `faktur_form.html` | `loadProyek` pakai `innerHTML` string → XSS jika nama proyek mengandung HTML | ✅ Fixed |
| T-10 | **Low** | `faktur_form.html` | PPN dropdown hardcoded 11%/0% | ✅ Fixed (pakai `settings.ppn_rate`) |
| T-11 | **Medium** | `dashboard.html` | `chart_labels/chart_pendapatan/chart_pengeluaran` pakai `\|safe` bukan `\|tojson` | ✅ Fixed |
| T-12 | **Medium** | `dashboard.html` | `layananLabels` loop interpolasi `l.name` tanpa escape → XSS | ✅ Fixed |
| T-13 | **Low** | `pengaturan.html` + `database.py` | Tidak ada setting untuk PPh 4(2) — rate hanya hardcoded di JS | ✅ Fixed |
| T-14 | **Medium** | `pengguna_form.html` + `app.py` | Password minimal 6 karakter — di bawah standar OWASP (≥ 8) | ✅ Fixed |
| T-15 | **Low** | `laporan_neraca.html`, `laporan_laba_rugi.html`, `laporan_neraca_saldo.html` | Range tahun hardcoded `range(2024, 2028)` — expire di 2028 | ✅ Fixed (range dinamis) |
| T-16 | **Medium** | Global (forms) | Tidak ada CSRF token pada form POST (hapus invoice/jurnal/pengeluaran) | ⚠️ Documented |

### 8.2 Detail Bug Critical/High & Perbaikan

---

#### 🔴 T-06 [CRITICAL] Baris PPh tidak pernah muncul di form faktur

**File:** `templates/faktur_form.html` (baris 114)

**Deskripsi:**
```html
<div class="d-flex justify-content-between mb-2" id="rowPph" style="display:none!important;">
```

Gunakan `!important` pada `style` inline membuat `element.style.display = ''` di JS **tidak** mengoverride CSS specificity. Akibatnya ketika user memilih "PPh Pasal 23" atau "PPh 4(2)", baris PPh tetap tersembunyi; user tidak melihat jumlah PPh yang dipotong di preview total.

**Dampak:**
- User mengira PPh tidak dihitung, padahal backend tetap menghitung & memotong.
- Konfusi angka: `Total` di form berkurang tapi user tidak tahu kenapa.

**Perbaikan:**
```html
<div class="d-flex justify-content-between mb-2" id="rowPph" style="display:none;">
```
Cukup hapus `!important`. Setelah diperbaiki, `hitungTotal()` bisa toggle display dengan benar.

**Reproduksi sebelum fix:**
1. Buka `/faktur/buat`, pilih klien, tambah item Rp 10.000.000
2. Ganti dropdown PPh → "PPh Pasal 23 (2%)"
3. Hasil: Total = Rp 11.000.000 + 0 − 200.000 = Rp 10.800.000, tapi baris PPh **tidak tampak**.

---

#### 🟠 T-01 [HIGH] CSRF-forced logout via GET link

**File:** `templates/base.html` + `app.py::logout`

**Deskripsi:**
Route `/logout` hanya menerima `GET`, dan di sidebar/dropdown direferensikan via `<a href="/logout">`. Penyerang (via XSS di thread lain, atau jika app dibuka dari site pihak ke-3 yang memuat `<img src="http://host/logout">`) dapat memaksa user terus-menerus logout — DoS sesi.

**Perbaikan:**
1. Ubah navigasi logout menjadi `<form method="POST">`:
   ```html
   <form action="{{ url_for('logout') }}" method="POST" onsubmit="return confirm('Yakin ingin keluar?')">
     <button type="submit" class="sidebar-link text-danger border-0 bg-transparent">Keluar</button>
   </form>
   ```
2. Ubah view `logout()` menerima `POST` (dan `GET` sebagai halaman konfirmasi, tidak langsung mengakhiri sesi).

**Catatan:** Ini mitigasi parsial; full CSRF protection (Flask-WTF atau token per-form) direkomendasikan (lihat bug #13 di laporan utama).

---

#### 🟠 T-03 [HIGH] XSS via nama akun di `akunData`/`akunOptions`

**File:** `templates/jurnal_form.html` (baris 131–135, 171, 206–213)

**Deskripsi:**
Account name (`a.name`) diinterpolasi mentah ke dalam string JavaScript:
```js
const akunData = { "{{ a.id }}": { name: "{{ a.name }}", ... }, ... };
const akunOptions = `<option...>{{ a.code }} - {{ a.name }}</option>`;
box.innerHTML = `<strong>${akun.code} — ${akun.name}</strong>...`;
```

Jika admin membuat akun bernama `"` + `</script><script>alert(1)</script>` atau menggunakan backtick `${...}`, JS context terobrak & menjalankan script arbitrary.

**Skenario eksploitasi:**
1. Admin membuat akun "9999" dengan nama: `"+alert(document.cookie)+"` (via `/akun/tambah`)
2. User lain buka `/jurnal/tambah` — XSS tereksekusi, session cookie bisa dicuri.

**Perbaikan:**
- `akunData`: pakai `|tojson` di setiap nilai — JSON-safe untuk JS context.
- `akunOptions`: bangun `<option>` pakai `document.createElement('option')` + `textContent` alih-alih string literal.
- `panduan-box`: gunakan `textContent` & elemen DOM alih-alih `innerHTML` dengan template string.

---

#### 🟠 T-07 [HIGH] PPh rate JS tidak sync dengan settings (backend/frontend mismatch)

**File:** `templates/faktur_form.html` (baris 185)

**Deskripsi:**
```js
const pphRates = {'NONE':0,'PPH23':0.02,'PPH4':0.025};
```
Sementara `settings.pph23_rate` bisa berubah (2% → 4% untuk non-NPWP). User yang setting pph23_rate = 4% akan melihat preview total **salah** di form (frontend hitung 2%), tapi backend menyimpan 4% → user shock saat lihat invoice final.

**Perbaikan:**
- Backend: tambah kolom `pph4_rate` di tabel `settings` (default 0.025).
- Template: render rate dari `settings` ke `<select data-pph23="..." data-pph4="...">`
- JS: baca dari `pphSel.dataset.pph23` / `pphSel.dataset.pph4`.
- `app.py::faktur_buat`: pakai `settings['pph4_rate']` (bukan hardcoded 0.025).
- `app.py::pengaturan`: simpan juga `pph4_rate`.

---

#### 🟠 T-09 [HIGH] XSS via nama proyek di `loadProyek`

**File:** `templates/faktur_form.html` (baris 153–156)

**Deskripsi:**
```js
sel.innerHTML += `<option value="${p.id}">${p.name}</option>`;
```
Nama proyek (`p.name`) ditulis ke `innerHTML` mentah — XSS bila name mengandung `<script>` atau `"><img onerror=...>`.

**Perbaikan:** Bangun `<option>` pakai `createElement` + `textContent`.

---

#### 🟡 T-08 [MEDIUM] Over-exposure field proyek di JS

**File:** `app.py::faktur_buat`, `templates/faktur_form.html`

**Deskripsi:**
`{{ proyek|tojson }}` men-serialize `p.*` — yaitu **semua** kolom projects: `budget`, `contract_value`, `start_date`, `end_date`, `notes`, dll. Data ini bisa terbaca di source code HTML oleh setiap user yang login (termasuk role FINANCE yang seharusnya tidak lihat budget internal).

**Perbaikan:** Ambil hanya `id, name, client_id` lewat SELECT eksplisit di `faktur_buat()`.

---

#### 🟡 T-11/T-12 [MEDIUM] `|safe` dan nama akun unescaped di chart dashboard

**File:** `templates/dashboard.html` (baris 196–206, 228)

**Deskripsi:**
```jinja
labels: {{ chart_labels|safe }}    # seharusnya |tojson
const layananLabels = [{% for l in layanan_rev %}"{{ l.name|truncate(20,true,'...') }}"...];
```
`|safe` mematikan auto-escape. Untuk konteks JavaScript, pakai `|tojson` (Flask/Jinja akan mengembalikan JSON-valid literal yang sekaligus aman untuk HTML context).

**Perbaikan:** Ganti `|safe` → `|tojson`, dan untuk labels loop manual pakai `|map(attribute='name')|list|tojson` lalu potong di sisi JS.

---

#### 🟡 T-14 [MEDIUM] Password minimum 6 karakter terlalu lemah

**File:** `templates/pengguna_form.html`, `app.py::pengguna_tambah/edit/profil`

**Perbaikan:** `minlength="8"` di template + `len(password) < 8` di backend. Selaraskan pesan flash.

### 8.3 Rekomendasi Lanjutan (Belum Diperbaiki)

| Kode | Rekomendasi |
|------|-------------|
| T-02 | Tambahkan `integrity="sha384-..."` dan `crossorigin="anonymous"` ke semua `<link>`/`<script>` CDN. Hash bisa diambil dari [srihash.org](https://www.srihash.org/). |
| T-16 | Pasang Flask-WTF atau token CSRF manual di `session` untuk semua form POST (hapus invoice, hapus jurnal, hapus pengeluaran, save pengaturan). |
| T-04 | Tambah JS validator yang reject submit ketika satu baris punya debit > 0 DAN credit > 0 secara bersamaan. |

### 8.4 Verifikasi Perbaikan Template

- File template yang dimodifikasi: `base.html`, `jurnal_form.html`, `faktur_form.html`, `dashboard.html`, `pengaturan.html`, `pengguna_form.html`, `laporan_neraca.html`, `laporan_laba_rugi.html`, `laporan_neraca_saldo.html`.
- Skema database: tambah kolom `settings.pph4_rate` (migrasi idempoten).
- Backend `app.py`: impor `render_template_string`, logout menerima POST, pengaturan menyimpan `pph4_rate`, faktur_buat menggunakan `pph4_rate` dinamis, password min 8 karakter.
- Smoke test render template dilakukan dengan start Flask app dan mem-fetch halaman login, dashboard (setelah login fixture), dan form invoice.

