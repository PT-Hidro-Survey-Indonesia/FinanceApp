# Panduan Instalasi & Penggunaan
# Sistem Akuntansi Profesional Hidrosurvey.id

**Update 2026-04-25** — Fitur lengkap dengan RAB, pajak kompleks, user authentication

## Persyaratan
- Python 3.11+ (tested on 3.14)
- pip (Python package manager)
- Git (optional, untuk version control)

## Instalasi

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

Atau manual:
```bash
pip install Flask==3.0.0 Flask-WTF==1.2.1 Werkzeug==3.0.1 python-dateutil==2.8.2 reportlab==4.0.7 python-dotenv==1.0.1 gunicorn==21.2.0
```

### 2. Setup Environment (Opsional)
Salin `.env.example` → `.env` dan edit:
```bash
cp .env.example .env
```

Isi nilai penting (terutama `SECRET_KEY` untuk production):
```env
SECRET_KEY=your-secure-random-string
DB_PATH=/path/to/database.db    # Default: hidrosurvey_akuntansi.db
PORT=5000
```

### 3. Jalankan Aplikasi

**Development:**
```bash
python run.py
```
Browser: **http://127.0.0.1:5000**

**Production (Gunicorn):**
```bash
gunicorn wsgi:app --bind 0.0.0.0:5000
```

**Reset Database (Fresh Start):**
```bash
python -c "import database; database.init_db()"
```

### 4. Login Default
- Username: `admin`
- Password: `hidrosurvey2026`

> ⚠️ Change password setelah pertama kali login!

---

## Fitur Utama (2026-04-25)

### Transaksi & Keuangan
- **Jurnal Umum (General Ledger)** — Double-entry bookkeeping dengan auto-numbering (JNL-2026-001)
- **Faktur Penjualan (Invoices)** — Invoice profesional dengan:
  - PPN (11%) + PPh 23 (2%) + PPh 4(2) (2.5%) otomatis
  - Linked ke klien & proyek
  - Status: DRAFT → POSTED → PAID
  - Multi-item dengan unit price
  
- **Penerimaan Pembayaran** — Track pembayaran invoice dengan:
  - Payment method (TRANSFER, CASH, CEKK)
  - Bank reference & notes
  - Auto-posting ke jurnal
  
- **Pengeluaran (Expenses)** — Catat semua biaya:
  - Linked ke proyek & akun biaya
  - Receipt tracking
  - Auto-jurnal untuk transparansi
  
- **Buku Besar (Ledger)** — View transaksi per akun dengan filter tanggal

### Perencanaan & Budget
- **RAB (Rencana Anggaran Biaya)** — Budget estimates untuk proposal:
  - Sections (A, B, C, D, E): Equipment, Lab, Transport, etc
  - Item-level: description, quantity, unit price, amount
  - Contingency calculation
  - Status: DRAFT → APPROVED → INVOICED
  - Link ke invoice (otomatis jadi line items)

### Laporan Keuangan
- **Neraca Saldo (Trial Balance)** — Debit/credit balance per akun
- **Laporan Laba Rugi (Income Statement)** — Pendapatan − Biaya = Profit/Loss
- **Neraca (Balance Sheet)** — Aset = Kewajiban + Ekuitas
- **Buku Besar (General Ledger)** — Running balance per akun

### Data Master
- **Klien** — Manage customers (Individu, Korporat, Pemerintah):
  - Contact, NPWP, address tracking
  - Status aktif/inactive
  
- **Proyek** — Link ke klien, track contract value & status
  
- **Bagan Akun (Chart of Accounts)** — 67 default accounts:
  - Hierarchical structure (parent-child)
  - Asset, Liability, Equity, Revenue, Expense
  - Customizable

### User & Settings
- **Authentication** — Role-based access (ADMIN, FINANCE)
- **Settings** — Company info:
  - Name, address, phone, email, website, NPWP
  - Tax rates (PPN, PPh 23, PPh 4)
  - Fiscal year start (default: Jan)
  - Signature & signer info
  - Redenominasi mode (3-digit denomination)

---

## Chart of Accounts (67 Akun Default)

### Aset (1xxx)
| Kode | Akun | Normal Balance |
|------|------|---|
| 1101 | Kas Tunai | DEBIT |
| 1102-1104 | Bank BCA/BRI/Mandiri | DEBIT |
| 1201-1203 | Piutang Klien | DEBIT |
| 1301 | PPN Masukan | DEBIT |
| 1302 | Biaya Dibayar Dimuka | DEBIT |
| 1304-1305 | PPh Dibayar Dimuka | DEBIT |
| 1401-1405 | Aset Tetap (Peralatan, Kendaraan, IT) | DEBIT |
| 1490 | Akumulasi Penyusutan | CREDIT |

### Kewajiban (2xxx)
| Kode | Akun | Normal Balance |
|------|------|---|
| 2101 | Utang Usaha | CREDIT |
| 2102 | PPN Keluaran (Terutang) | CREDIT |
| 2103 | Utang PPh 23 Dipotong | CREDIT |
| 2104 | Biaya Masih Harus Dibayar | CREDIT |
| 2105 | Pendapatan Diterima Dimuka | CREDIT |

### Ekuitas (3xxx)
| Kode | Akun | Normal Balance |
|------|------|---|
| 3101 | Modal Disetor | CREDIT |
| 3102 | Laba Ditahan | CREDIT |
| 3103 | Laba/Rugi Tahun Berjalan | CREDIT |

### Pendapatan (4xxx) — Revenue
| Kode | Jasa Hydrosurvey |
|------|---|
| 4101 | Deteksi Air Tanah & Rekomendasi Bor |
| 4102 | Survei Hidrogeologi |
| 4103 | Geolistrik VES & ERT |
| 4104 | Uji Kualitas Air & Hidrogeokimia |
| 4105 | Pemodelan Air Tanah |
| 4106 | GIS & Pemetaan |
| 4107 | Survey Geodesi (Drone/GNSS/TS) |
| 4108 | Pendampingan Pengeboran |
| 4109 | Pendapatan Lainnya |

### Biaya Langsung (5100s) — COGS
| Kode | Biaya |
|------|---|
| 5101 | Biaya Survei & Observasi Lapangan |
| 5102 | Biaya Sewa Peralatan |
| 5103 | Biaya Transportasi & Akomodasi Lapangan |
| 5104 | Biaya Tenaga Ahli & Surveyor |
| 5105 | Biaya Laboratorium & Analisis |
| 5106 | Biaya Software & Lisensi GIS |
| 5107 | Biaya Bahan & Material Lapangan |

### Biaya Operasional (5200s)
| Kode | Biaya |
|------|---|
| 5201 | Beban Gaji & Tunjangan Tim |
| 5202 | Beban Sewa Kantor |
| 5203 | Beban Listrik & Air |
| 5204 | Beban Internet & Komunikasi |
| 5205 | Beban ATK & Perlengkapan Kantor |
| 5206 | Beban Pemasaran & Promosi |
| 5207 | Beban Administrasi & Legalitas |
| 5208 | Beban Penyusutan Aset Tetap |
| 5209 | Beban Bunga & Keuangan |
| 5210 | Beban Lainnya |

---

## Alur Kerja Standar

### Workflow 1: Dari Penawaran ke Invoice
```
1. Setup Klien & Proyek
   → Buat RAB (budget estimate) untuk proposal
   → Status: DRAFT (bisa edit/delete)

2. Approval
   → Status: APPROVED (locked, no edit)

3. Billing
   → Create Invoice from RAB
   → RAB status: INVOICED
   → Invoice auto-populated dengan item dari RAB

4. Jurnal Otomatis
   → Dr. Piutang Klien (1201-1203)
   → Cr. Pendapatan Jasa (4101-4109)
   → Dr. PPN Masukan / Kredit Pajak (jika applicable)
```

### Workflow 2: Expense & Cost Tracking
```
1. Catat Pengeluaran (Expenses)
   → Pilih akun biaya (5101-5210)
   → Link ke proyek
   → Jurnal auto-posting

2. Journal Entry:
   → Dr. Biaya (5101-5210)
   → Cr. Bank / Utang Usaha (2101)
```

### Workflow 3: Payment Reception
```
1. Klien Transfer
   → Catat Penerimaan Pembayaran
   → Pilih invoice yang dibayar
   → Method: TRANSFER / CASH / CHECK

2. Jurnal Auto:
   → Dr. Bank (1102-1104)
   → Cr. Piutang Klien (1201-1203)
   → Status invoice: PAID
```

### Workflow 4: Month-End Close
```
1. Review Transaksi → Verify posting
2. Check Laporan Laba Rugi (Revenue − Expenses = Profit)
3. Check Neraca (Assets = Liabilities + Equity)
4. Check Neraca Saldo (Debit = Credit total)
5. Adjustment journals jika diperlukan
```

---

## Key Features Highlight

### Pajak Otomatis
- **PPN (11%)** — Included pada invoice, posting ke 2102 (Hutang PPN)
- **PPh 23 (2%)** — For service contractor, posting ke 2103 (Hutang PPh 23), kredit ke 1304
- **PPh 4(2) (2.5%)** — For certain services, posting ke 2104, kredit ke 1305
- Configurable di Settings

### Journal Auto-Reverse
- Create journal dengan `auto_reverse_on` date
- Sistem otomatis reverse (debit ↔ credit) di tanggal tersebut
- Untuk akrual entries & adjustments

### User Roles
- **ADMIN** — Full akses, manage users, settings, all transactions
- **FINANCE** — View & input transactions, reports, read-only settings

### Nominal Format
- Input: Accept both `1500000` dan `1.500.000,00` (Indonesia format)
- Output: Format Rupiah sesuai PUEBI — `Rp1.500.000,00`
- Redenominasi mode (experimental): Divide by 1,000 untuk nominal besar

---

## Troubleshooting

| Issue | Solusi |
|-------|--------|
| UnicodeEncodeError saat run | Set `PYTHONIOENCODING=utf-8 python run.py` (Windows) |
| Database locked | Close semua koneksi, restart app |
| Invoice number conflict | Sistem auto-increment dengan race-condition protection |
| Pajak tidak muncul | Check Settings → Tax rates enabled |

---

## Development & Deployment

### Local Development
```bash
python run.py          # Port 5000, debug=False
```

### Production (Gunicorn)
```bash
gunicorn wsgi:app --workers 4 --bind 0.0.0.0:5000
```

### Environment Variables untuk Production
```bash
export SECRET_KEY="generated-secure-key-here"
export DB_PATH="/var/data/hidrosurvey_akuntansi.db"
export FLASK_ENV="production"
```

### Database Backup
```bash
cp hidrosurvey_akuntansi.db hidrosurvey_akuntansi_$(date +%Y%m%d_%H%M%S).bak
```

---

## File Structure

```
.
├── app.py                       # Flask app (routes, views, logic)
├── database.py                  # SQLite schema, migrations, helpers
├── run.py                       # Development server entry
├── wsgi.py                      # Production WSGI entry
├── requirements.txt             # Dependencies
├── .env.example                 # Environment template
├── CARA_PAKAI.md               # This guide
├── CLAUDE.md                   # Dev quick-reference
├── templates/                   # HTML templates (30+ files)
├── static/                      # CSS, JS (if any)
├── hidrosurvey_akuntansi.db    # SQLite database
└── _archives/                   # Old backups & demo files
```

---

**Last Updated:** 2026-04-25  
**Version:** 1.0 Production  
**Developed by:** Ahsani (IT) | Taqiy (Finance)

*Hidrosurvey.id — "Kita bukan sekadar detektor, kita adalah problem solver"*
