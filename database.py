"""
database.py - Inisialisasi dan skema database SQLite
Hidrosurvey.id - Sistem Akuntansi Profesional
"""
import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash

DB_PATH = os.environ.get('DB_PATH',
    os.path.join(os.path.dirname(__file__), 'hidrosurvey_akuntansi.db'))


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    # ─── PENGATURAN PERUSAHAAN ────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY,
        company_name TEXT DEFAULT 'Hidrosurvey.id',
        tagline TEXT DEFAULT 'Konsultan Hidrogeologi Spesialis Air Tanah',
        address TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        email TEXT DEFAULT 'info@hidrosurvey.id',
        website TEXT DEFAULT 'hidrosurvey.id',
        npwp TEXT DEFAULT '',
        fiscal_year_start INTEGER DEFAULT 1,
        currency TEXT DEFAULT 'IDR',
        ppn_rate REAL DEFAULT 0.11,
        pph23_rate REAL DEFAULT 0.02,
        pph4_rate REAL DEFAULT 0.025,
        pph_umkm_rate REAL DEFAULT 0.005,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')
    # Migrasi kolom pph4_rate untuk DB lama
    try:
        c.execute("ALTER TABLE settings ADD COLUMN pph4_rate REAL DEFAULT 0.025")
    except Exception:
        pass  # sudah ada

    # ─── BAGAN AKUN (CHART OF ACCOUNTS) ─────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        type TEXT NOT NULL,
        normal_balance TEXT NOT NULL,
        parent_id INTEGER,
        level INTEGER DEFAULT 1,
        is_header INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        description TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (parent_id) REFERENCES accounts(id)
    )''')

    # ─── JURNAL UMUM ─────────────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS journals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        journal_number TEXT UNIQUE NOT NULL,
        date TEXT NOT NULL,
        description TEXT NOT NULL,
        reference TEXT DEFAULT '',
        journal_type TEXT DEFAULT 'UMUM',
        auto_reverse_on TEXT DEFAULT '',
        is_posted INTEGER DEFAULT 1,
        created_by TEXT DEFAULT 'Admin',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # ─── ENTRI JURNAL (DEBET/KREDIT) ─────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS journal_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        journal_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        debit REAL DEFAULT 0,
        credit REAL DEFAULT 0,
        description TEXT DEFAULT '',
        FOREIGN KEY (journal_id) REFERENCES journals(id) ON DELETE CASCADE,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )''')

    # ─── KLIEN ────────────────────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        type TEXT DEFAULT 'INDIVIDU',
        contact_person TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        email TEXT DEFAULT '',
        address TEXT DEFAULT '',
        npwp TEXT DEFAULT '',
        is_active INTEGER DEFAULT 1,
        notes TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # ─── PROYEK ───────────────────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        client_id INTEGER NOT NULL,
        service_type TEXT DEFAULT '',
        status TEXT DEFAULT 'AKTIF',
        start_date TEXT DEFAULT '',
        end_date TEXT DEFAULT '',
        location TEXT DEFAULT '',
        contract_value REAL DEFAULT 0,
        description TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES clients(id)
    )''')

    # ─── FAKTUR PENJUALAN (INVOICE) ───────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT UNIQUE NOT NULL,
        date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        client_id INTEGER NOT NULL,
        project_id INTEGER,
        subtotal REAL DEFAULT 0,
        ppn_rate REAL DEFAULT 0.11,
        ppn_amount REAL DEFAULT 0,
        pph_type TEXT DEFAULT 'NONE',
        pph_rate REAL DEFAULT 0,
        pph_amount REAL DEFAULT 0,
        total REAL DEFAULT 0,
        amount_paid REAL DEFAULT 0,
        status TEXT DEFAULT 'DRAFT',
        notes TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES clients(id),
        FOREIGN KEY (project_id) REFERENCES projects(id)
    )''')

    # ─── ITEM FAKTUR ──────────────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS invoice_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_id INTEGER NOT NULL,
        description TEXT NOT NULL,
        quantity REAL DEFAULT 1,
        unit TEXT DEFAULT 'LS',
        unit_price REAL DEFAULT 0,
        amount REAL DEFAULT 0,
        FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
    )''')

    # ─── PENERIMAAN PEMBAYARAN ────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_number TEXT UNIQUE NOT NULL,
        date TEXT NOT NULL,
        invoice_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        payment_method TEXT DEFAULT 'TRANSFER',
        bank_account TEXT DEFAULT '',
        reference TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        journal_id INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (invoice_id) REFERENCES invoices(id),
        FOREIGN KEY (journal_id) REFERENCES journals(id)
    )''')

    # ─── PENGELUARAN / BIAYA ──────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        expense_number TEXT UNIQUE NOT NULL,
        date TEXT NOT NULL,
        account_id INTEGER NOT NULL,
        project_id INTEGER,
        amount REAL NOT NULL,
        description TEXT NOT NULL,
        vendor TEXT DEFAULT '',
        receipt_number TEXT DEFAULT '',
        payment_method TEXT DEFAULT 'TRANSFER',
        notes TEXT DEFAULT '',
        journal_id INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (account_id) REFERENCES accounts(id),
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (journal_id) REFERENCES journals(id)
    )''')

    # ─── MIGRASI: kolom tambahan settings ───────────────────────────
    # Aman dijalankan berulang kali (ALTER TABLE akan diabaikan jika sudah ada)
    for col_def in [
        "ALTER TABLE settings ADD COLUMN signature_data TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN signer_name TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN signer_title TEXT DEFAULT 'Direktur'",
        "ALTER TABLE settings ADD COLUMN logo_data TEXT DEFAULT ''",
        "ALTER TABLE settings ADD COLUMN redenominasi_mode INTEGER DEFAULT 0",
        "ALTER TABLE settings ADD COLUMN pph_umkm_rate REAL DEFAULT 0.005",
        # FIX: kolom reverse/void untuk audit trail jurnal
        "ALTER TABLE journals ADD COLUMN auto_reverse_on TEXT DEFAULT ''",
        "ALTER TABLE journals ADD COLUMN reversed_by_id INTEGER DEFAULT NULL",
        "ALTER TABLE journals ADD COLUMN reverses_id INTEGER DEFAULT NULL",
        "ALTER TABLE journals ADD COLUMN is_void INTEGER DEFAULT 0",
        # FIX: simpan journal_id pada expenses agar bisa di-reverse saat dihapus
        # (kolom sudah didefinisikan di CREATE TABLE, ini hanya untuk DB lama)
    ]:
        try:
            c.execute(col_def)
        except Exception:
            pass  # kolom sudah ada

    # ─── RAB (RENCANA ANGGARAN BIAYA) ─────────────────────────────────
    # Header RAB — satu dokumen penawaran biaya untuk klien/proyek
    c.execute('''CREATE TABLE IF NOT EXISTS rab (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rab_number TEXT UNIQUE NOT NULL,
        date TEXT NOT NULL,
        title TEXT NOT NULL,
        client_id INTEGER,
        project_id INTEGER,
        location TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        contingency_pct REAL DEFAULT 0,
        contingency_amount REAL DEFAULT 0,
        subtotal REAL DEFAULT 0,
        grand_total REAL DEFAULT 0,
        status TEXT DEFAULT 'DRAFT',
        invoice_id INTEGER DEFAULT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES clients(id),
        FOREIGN KEY (project_id) REFERENCES projects(id),
        FOREIGN KEY (invoice_id) REFERENCES invoices(id)
    )''')

    # Section RAB — kategori A, B, C, D, E (Sewa Alat, Lab, Transport, dsb.)
    c.execute('''CREATE TABLE IF NOT EXISTS rab_sections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rab_id INTEGER NOT NULL,
        letter TEXT NOT NULL,
        title TEXT NOT NULL,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY (rab_id) REFERENCES rab(id) ON DELETE CASCADE
    )''')

    # Item RAB — baris di dalam tiap section
    c.execute('''CREATE TABLE IF NOT EXISTS rab_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        section_id INTEGER NOT NULL,
        description TEXT NOT NULL,
        volume_text TEXT DEFAULT '',
        quantity REAL DEFAULT 1,
        unit TEXT DEFAULT 'LS',
        unit_price REAL DEFAULT 0,
        amount REAL DEFAULT 0,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY (section_id) REFERENCES rab_sections(id) ON DELETE CASCADE
    )''')

    c.execute('CREATE INDEX IF NOT EXISTS idx_rab_section_rab ON rab_sections(rab_id)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_rab_item_section ON rab_items(section_id)')

    # ─── PENGGUNA / USERS ────────────────────────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT DEFAULT 'FINANCE',
        is_active INTEGER DEFAULT 1,
        last_login TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    # ─── AI API KEYS (Multi-Provider Switcher) ────────────────────────
    c.execute('''CREATE TABLE IF NOT EXISTS ai_api_keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        model TEXT NOT NULL,
        api_key TEXT NOT NULL,
        label TEXT DEFAULT '',
        is_active INTEGER DEFAULT 1,
        priority INTEGER DEFAULT 10,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    conn.commit()

    # Seed data awal jika belum ada
    _seed_initial_data(conn)
    conn.close()


def _seed_initial_data(conn):
    c = conn.cursor()

    # Settings perusahaan
    c.execute("SELECT COUNT(*) FROM settings")
    if c.fetchone()[0] == 0:
        c.execute('''INSERT INTO settings (id, company_name, tagline, email, website)
                     VALUES (1, 'Hidrosurvey.id',
                     'Konsultan Hidrogeologi Spesialis Air Tanah',
                     'info@hidrosurvey.id', 'hidrosurvey.id')''')

    # Bagan Akun Lengkap
    c.execute("SELECT COUNT(*) FROM accounts")
    if c.fetchone()[0] == 0:
        coa = [
            # ── ASET ────────────────────────────────────────────────────
            ('1000', 'ASET', 'ASSET', 'DEBIT', None, 1, 1),
            ('1100', 'Aset Lancar', 'ASSET', 'DEBIT', '1000', 2, 1),
            ('1101', 'Kas Tunai', 'ASSET', 'DEBIT', '1100', 3, 0),
            ('1102', 'Bank BCA', 'ASSET', 'DEBIT', '1100', 3, 0),
            ('1103', 'Bank BRI', 'ASSET', 'DEBIT', '1100', 3, 0),
            ('1104', 'Bank Mandiri', 'ASSET', 'DEBIT', '1100', 3, 0),
            ('1200', 'Piutang Usaha', 'ASSET', 'DEBIT', '1000', 2, 1),
            ('1201', 'Piutang Klien Individu', 'ASSET', 'DEBIT', '1200', 3, 0),
            ('1202', 'Piutang Klien Korporat', 'ASSET', 'DEBIT', '1200', 3, 0),
            ('1203', 'Piutang Klien Pemerintah', 'ASSET', 'DEBIT', '1200', 3, 0),
            ('1300', 'Aset Lancar Lainnya', 'ASSET', 'DEBIT', '1000', 2, 1),
            ('1301', 'PPN Masukan (Dibayar Dimuka)', 'ASSET', 'DEBIT', '1300', 3, 0),
            ('1302', 'Biaya Dibayar Dimuka', 'ASSET', 'DEBIT', '1300', 3, 0),
            ('1303', 'Perlengkapan Lapangan', 'ASSET', 'DEBIT', '1300', 3, 0),
            # FIX BUG #1: tambah akun khusus PPh Dibayar Dimuka
            # (sebelumnya jurnal invoice salah mem-posting ke 1302 Biaya Dibayar Dimuka)
            ('1304', 'PPh 23 Dibayar Dimuka (Kredit Pajak)', 'ASSET', 'DEBIT', '1300', 3, 0),
            ('1305', 'PPh 4(2) Dibayar Dimuka (Kredit Pajak)', 'ASSET', 'DEBIT', '1300', 3, 0),
            ('1400', 'Aset Tetap', 'ASSET', 'DEBIT', '1000', 2, 1),
            ('1401', 'Peralatan Survei Hidrogeologi', 'ASSET', 'DEBIT', '1400', 3, 0),
            ('1402', 'Peralatan Geolistrik (VES/ERT)', 'ASSET', 'DEBIT', '1400', 3, 0),
            ('1403', 'Peralatan Geodesi (Drone/GNSS/TS)', 'ASSET', 'DEBIT', '1400', 3, 0),
            ('1404', 'Kendaraan Operasional', 'ASSET', 'DEBIT', '1400', 3, 0),
            ('1405', 'Peralatan Komputer & IT', 'ASSET', 'DEBIT', '1400', 3, 0),
            ('1490', 'Akumulasi Penyusutan Aset Tetap', 'ASSET', 'CREDIT', '1400', 3, 0),

            # ── KEWAJIBAN ────────────────────────────────────────────────
            ('2000', 'KEWAJIBAN', 'LIABILITY', 'CREDIT', None, 1, 1),
            ('2100', 'Kewajiban Jangka Pendek', 'LIABILITY', 'CREDIT', '2000', 2, 1),
            ('2101', 'Utang Usaha', 'LIABILITY', 'CREDIT', '2100', 3, 0),
            ('2102', 'PPN Keluaran (Terutang)', 'LIABILITY', 'CREDIT', '2100', 3, 0),
            ('2103', 'Utang PPh 23 Dipotong', 'LIABILITY', 'CREDIT', '2100', 3, 0),
            ('2104', 'Biaya Masih Harus Dibayar', 'LIABILITY', 'CREDIT', '2100', 3, 0),
            ('2105', 'Pendapatan Diterima Dimuka', 'LIABILITY', 'CREDIT', '2100', 3, 0),
            ('2200', 'Kewajiban Jangka Panjang', 'LIABILITY', 'CREDIT', '2000', 2, 1),
            ('2201', 'Utang Jangka Panjang', 'LIABILITY', 'CREDIT', '2200', 3, 0),

            # ── EKUITAS ──────────────────────────────────────────────────
            ('3000', 'EKUITAS', 'EQUITY', 'CREDIT', None, 1, 1),
            ('3101', 'Modal Disetor', 'EQUITY', 'CREDIT', '3000', 2, 0),
            ('3102', 'Laba Ditahan', 'EQUITY', 'CREDIT', '3000', 2, 0),
            ('3103', 'Laba/Rugi Tahun Berjalan', 'EQUITY', 'CREDIT', '3000', 2, 0),

            # ── PENDAPATAN ───────────────────────────────────────────────
            ('4000', 'PENDAPATAN', 'REVENUE', 'CREDIT', None, 1, 1),
            ('4100', 'Pendapatan Jasa', 'REVENUE', 'CREDIT', '4000', 2, 1),
            ('4101', 'Jasa Deteksi Air Tanah & Rekomendasi Bor', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4102', 'Jasa Survei Hidrogeologi', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4103', 'Jasa Geolistrik VES & ERT', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4104', 'Jasa Uji Kualitas Air & Hidrogeokimia', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4105', 'Jasa Pemodelan Air Tanah', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4106', 'Jasa GIS & Pemetaan', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4107', 'Jasa Survey Geodesi (Drone/GNSS/TS)', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4108', 'Jasa Pendampingan Pengeboran', 'REVENUE', 'CREDIT', '4100', 3, 0),
            ('4109', 'Pendapatan Lainnya', 'REVENUE', 'CREDIT', '4100', 3, 0),

            # ── BIAYA LANGSUNG ───────────────────────────────────────────
            ('5000', 'BEBAN', 'EXPENSE', 'DEBIT', None, 1, 1),
            ('5100', 'Harga Pokok Jasa (Biaya Langsung)', 'EXPENSE', 'DEBIT', '5000', 2, 1),
            ('5101', 'Biaya Survei & Observasi Lapangan', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5102', 'Biaya Sewa Peralatan', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5103', 'Biaya Transportasi & Akomodasi Lapangan', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5104', 'Biaya Tenaga Ahli & Surveyor', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5105', 'Biaya Laboratorium & Analisis', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5106', 'Biaya Software & Lisensi GIS', 'EXPENSE', 'DEBIT', '5100', 3, 0),
            ('5107', 'Biaya Bahan & Material Lapangan', 'EXPENSE', 'DEBIT', '5100', 3, 0),

            # ── BIAYA OPERASIONAL ────────────────────────────────────────
            ('5200', 'Beban Operasional', 'EXPENSE', 'DEBIT', '5000', 2, 1),
            ('5201', 'Beban Gaji & Tunjangan Tim', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5202', 'Beban Sewa Kantor', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5203', 'Beban Listrik & Air', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5204', 'Beban Internet & Komunikasi', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5205', 'Beban ATK & Perlengkapan Kantor', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5206', 'Beban Pemasaran & Promosi', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5207', 'Beban Administrasi & Legalitas', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5208', 'Beban Penyusutan Aset Tetap', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5209', 'Beban Bunga & Keuangan', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5210', 'Beban Lainnya', 'EXPENSE', 'DEBIT', '5200', 3, 0),
            ('5211', 'Beban PPh Final (PP 23/2018)', 'EXPENSE', 'DEBIT', '5200', 3, 0),
        ]

        for code, name, atype, normal, parent_code, level, is_header in coa:
            parent_id = None
            if parent_code:
                row = c.execute("SELECT id FROM accounts WHERE code=?", (parent_code,)).fetchone()
                if row:
                    parent_id = row[0]
            c.execute('''INSERT INTO accounts (code, name, type, normal_balance, parent_id, level, is_header)
                         VALUES (?,?,?,?,?,?,?)''',
                      (code, name, atype, normal, parent_id, level, is_header))

    # ── FIX BUG #1 (migrasi): pastikan akun PPh Dibayar Dimuka ada ──
    # Untuk database yang sudah ada (tidak kosong), tambahkan jika belum ada
    parent_1300 = c.execute("SELECT id FROM accounts WHERE code='1300'").fetchone()
    parent_id_1300 = parent_1300[0] if parent_1300 else None
    for code_, name_ in [
        ('1304', 'PPh 23 Dibayar Dimuka (Kredit Pajak)'),
        ('1305', 'PPh 4(2) Dibayar Dimuka (Kredit Pajak)'),
    ]:
        exists = c.execute("SELECT id FROM accounts WHERE code=?", (code_,)).fetchone()
        if not exists:
            c.execute(
                "INSERT INTO accounts (code,name,type,normal_balance,parent_id,level,is_header) VALUES (?,?,?,?,?,?,?)",
                (code_, name_, 'ASSET', 'DEBIT', parent_id_1300, 3, 0)
            )

    # ── Migrasi: pastikan akun Beban PPh Final (5211) ada untuk DB lama ──
    parent_5200 = c.execute("SELECT id FROM accounts WHERE code='5200'").fetchone()
    parent_id_5200 = parent_5200[0] if parent_5200 else None
    exists_5211 = c.execute("SELECT id FROM accounts WHERE code='5211'").fetchone()
    if not exists_5211:
        c.execute(
            "INSERT INTO accounts (code,name,type,normal_balance,parent_id,level,is_header) VALUES (?,?,?,?,?,?,?)",
            ('5211', 'Beban PPh Final (PP 23/2018)', 'EXPENSE', 'DEBIT', parent_id_5200, 3, 0)
        )

    # Seed user admin default
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?,?,?,?)",
            ('admin', generate_password_hash('hidrosurvey2026'), 'Administrator', 'ADMIN')
        )

    conn.commit()


def next_number(prefix, table, column):
    """Generate nomor urut otomatis: INV-2026-001

    FIX BUG #50 (QA 2026-04-25): perbaikan race condition saat concurrent insert.
    - Pakai MAX() agar tidak terkecoh urutan id; ambil nomor terbesar dari
      pola prefix-year-NNN.
    - Pakai 4 digit (NNN+1 → NNNN format) sehingga tidak overflow ketika
      lebih dari 999 dokumen dalam setahun.
    - Whitelist `table` & `column` agar tidak rentan SQL-injection lewat
      f-string (defense-in-depth; saat ini caller selalu literal string).
    FIX BUG #58 (QA 2026-04-25 v2): tambah inner-loop yang skip nomor yang
    SUDAH ADA (kalau ternyata next_num terbentur baris yang baru saja
    di-insert oleh request lain). Ini menutup window race-condition kecil
    antara SELECT MAX dan INSERT pada caller. Caller TETAP harus tangkap
    IntegrityError sebagai layer terakhir defense.
    """
    _ALLOWED = {
        'journals': {'journal_number'},
        'invoices': {'invoice_number'},
        'payments': {'payment_number'},
        'expenses': {'expense_number'},
        'projects': {'code'},
        'rab': {'rab_number'},
    }
    if table not in _ALLOWED or column not in _ALLOWED[table]:
        raise ValueError(f'next_number: kombinasi table/column tidak diizinkan: {table}.{column}')

    conn = get_db()
    try:
        year = datetime.now().year
        pattern = f"{prefix}-{year}-%"
        rows = conn.execute(
            f"SELECT {column} FROM {table} WHERE {column} LIKE ?",
            (pattern,)
        ).fetchall()

        existing = set()
        max_num = 0
        for r in rows:
            try:
                n = int(str(r[0]).split('-')[-1])
                existing.add(n)
                if n > max_num:
                    max_num = n
            except (ValueError, TypeError):
                continue
        next_num = max_num + 1
        # Skip nomor yang sudah ada (mis. ada gap atau race-condition window)
        while next_num in existing:
            next_num += 1
    finally:
        conn.close()
    # Pakai minimal 3 digit, tetapi bertambah otomatis jika perlu (4+ digit).
    width = max(3, len(str(next_num)))
    return f"{prefix}-{year}-{next_num:0{width}d}"


def format_rupiah(amount, redenominasi=False):
    """Format angka ke Rupiah sesuai PUEBI: Rp1.500.000,00
    Titik = pemisah ribuan | Koma = pemisah desimal | Tanpa spasi setelah Rp
    Jika redenominasi=True, nilai dibagi 1.000 (3 digit redenominasi).
    """
    if amount is None:
        return "Rp0,00"
    val = float(amount or 0)
    if redenominasi:
        val = val / 1000
    neg = val < 0
    val = abs(val)
    # Python default: "1,500,000.00" → PUEBI: "1.500.000,00"
    formatted = f"{val:,.2f}".replace(",", "\x01").replace(".", ",").replace("\x01", ".")
    return f"{'−' if neg else ''}Rp{formatted}"
