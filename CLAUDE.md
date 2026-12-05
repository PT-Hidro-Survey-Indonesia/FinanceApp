# Hidrosurvey.id — Sistem Akuntansi

**Tech Stack:** Flask + SQLite | Python 3.14 | Indonesian

## Quick Start

```bash
# Jalankan server
python run.py

# Buka browser
http://127.0.0.1:5000

# Login default
Username: admin
Password: hidrosurvey2026
```

## Struktur Kode

| File | Purpose |
|------|---------|
| `app.py` | Flask routes & views (900+ baris) |
| `database.py` | SQLite schema, migrations, seed data |
| `run.py` | Development server entry point |
| `wsgi.py` | Production WSGI entry (Gunicorn) |
| `requirements.txt` | Dependencies (Flask, Werkzeug, ReportLab, etc) |
| `.env.example` | Environment variables template |

## Database

**File:** `hidrosurvey_akuntansi.db` (SQLite)

**Main Tables:**
- `accounts` — Chart of Accounts (67 default accounts, ASET/KEWAJIBAN/EKUITAS/PENDAPATAN/BEBAN)
- `journals` — General ledger entries
- `journal_entries` — Debit/credit per journal
- `invoices` — Sales invoices (faktur penjualan)
- `payments` — Payment receipts (penerimaan pembayaran)
- `expenses` — Expenses/costs (pengeluaran)
- `clients` — Customer master data
- `projects` — Project codes & contracts
- `rab` — Budget estimates (Rencana Anggaran Biaya)
- `users` — User accounts (role: ADMIN/FINANCE)
- `settings` — Company info, tax rates, etc

**Reset Database:**
```bash
python -c "import database; database.init_db()"
```

## Key Features

### Accounting
- General ledger with auto-numbering (INV-2026-001, JNL-2026-001, etc)
- Chart of accounts: hierarchical, 67 default accounts
- Journals with auto-reverse capability
- PPN (11%), PPh 23 (2%), PPh 4(2) (2.5%) tax calculation

### Documents
- Invoices (with line items, tax calculation)
- Payments tracking
- Expense recording
- Budget proposals (RAB)

### Reports
- Income Statement (Laba Rugi)
- Balance Sheet (Neraca)
- Trial Balance (Neraca Saldo)
- General Ledger (Buku Besar)

### Security
- Password hashing (Werkzeug)
- Session cookies (HttpOnly, SameSite=Lax)
- Foreign key constraints enabled
- 5MB max request size

## Known Config

- **Default port:** 5000
- **Currency:** IDR (Rupiah)
- **Fiscal year start:** January (bulan 1)
- **Tax rates:** PPN 11%, PPh 23 2%, PPh 4 2.5%
- **Encoding:** UTF-8 (PYTHONIOENCODING=utf-8 on Windows)

## Common Tasks

| Task | Command |
|------|---------|
| Start app | `python run.py` |
| Reset DB | `python -c "import database; database.init_db()"` |
| Run tests | (test suite not present yet) |
| Deploy | `gunicorn wsgi:app` |

## Environment Variables

See `.env.example`:
- `SECRET_KEY` — Session secret (required for production)
- `DB_PATH` — Custom database path (default: `hidrosurvey_akuntansi.db`)
- `PORT` — Server port (default: 5000)

## Notes

- ASCII art in run.py requires UTF-8 encoding on Windows
- Database auto-migrates on startup (CREATE TABLE IF NOT EXISTS)
- All transactions use Indonesian account names & terminology
- Rupiah formatting: 1.500.000,00 (PUEBI standard)
- Reports built in Flask, PDF via ReportLab

## Archive

Backup & demo files moved to `_archives/` folder to keep root clean.

---
*Last updated: 2026-04-25*
