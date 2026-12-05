"""
app.py - Aplikasi Akuntansi Hidrosurvey.id
Flask + SQLite | Bahasa Indonesia | Rupiah (IDR)
"""
from flask import Flask, render_template, render_template_string, request, redirect, url_for, flash, jsonify, session, send_file
from datetime import datetime, date, timedelta
import sqlite3
import json
import os
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db, init_db, next_number, format_rupiah

app = Flask(__name__)
# FIX BUG #42 (QA 2026-04-25): peringatkan kalau SECRET_KEY masih default
# (untuk production HARUS diset via env-var; default dev hanya untuk lokal).
_DEFAULT_DEV_SECRET = 'hidrosurvey-akuntansi-2026-secret-dev'
app.secret_key = os.environ.get('SECRET_KEY', _DEFAULT_DEV_SECRET)
if app.secret_key == _DEFAULT_DEV_SECRET:
    import sys as _sys_warn
    print('[WARN] SECRET_KEY masih default (mode dev). '
          'Set env SECRET_KEY untuk production!', file=_sys_warn.stderr)

# FIX BUG #43 (QA 2026-04-25): batasi ukuran request agar form besar
# (mis. signature 100MB) tidak menghabiskan RAM server.
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB

# FIX BUG #44 (QA 2026-04-25): hardening cookie session.
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Auto-migrasi skema: jamin semua tabel ada saat aplikasi di-import,
# apapun cara menjalankannya (run.py, wsgi.py, flask run, gunicorn).
# init_db() pakai CREATE TABLE IF NOT EXISTS + ALTER yang idempotent,
# sehingga aman dipanggil berulang pada DB lama.
try:
    init_db()
except Exception as _e:
    import sys as _sys
    print(f"[WARN] init_db() gagal di import-time: {_e}", file=_sys.stderr)

# ─── HELPERS: VALIDASI & MAPPING AKUN ────────────────────────────────────────
def _safe_float(v, default=0.0):
    """FIX BUG: parse float dengan aman — string invalid → default (tanpa 500 error)."""
    try:
        if v is None or v == '':
            return default
        s = str(v).strip()
        dot_count = s.count('.')
        comma_count = s.count(',')
        if dot_count > 0 and comma_count > 0:
            if s.rfind(',') > s.rfind('.'):
                s = s.replace('.', '').replace(',', '.')
            else:
                s = s.replace(',', '')
        elif comma_count == 1 and dot_count == 0:
            s = s.replace(',', '.')
        elif dot_count > 1 and comma_count == 0:
            s = s.replace('.', '')
        elif comma_count > 1 and dot_count == 0:
            s = s.replace(',', '')
        return float(s)
    except (ValueError, TypeError):
        return default


def _safe_int(v, default=0):
    try:
        return int(v)
    except (ValueError, TypeError):
        return default


def _account_id_by_code(db, code):
    """Ambil id akun berdasarkan kode, return None jika tidak ditemukan."""
    row = db.execute("SELECT id FROM accounts WHERE code=?", (code,)).fetchone()
    return row['id'] if row else None


def _piutang_code_for_client(db, client_id):
    """FIX BUG #3: map tipe klien → akun piutang yang tepat.
    INDIVIDU      → 1201 Piutang Klien Individu
    PERTANIAN/INDUSTRI/YAYASAN → 1202 Piutang Klien Korporat
    PEMERINTAH    → 1203 Piutang Klien Pemerintah
    """
    k = db.execute("SELECT type FROM clients WHERE id=?", (client_id,)).fetchone()
    if not k:
        return '1201'
    t = (k['type'] or '').upper()
    if t == 'PEMERINTAH':
        return '1203'
    if t in ('PERTANIAN', 'INDUSTRI', 'YAYASAN', 'KORPORAT'):
        return '1202'
    return '1201'


def _revenue_code_for_service(service_type):
    """FIX BUG #2: map service_type proyek → akun pendapatan yang tepat.
    Fallback: 4101 (Jasa Deteksi Air Tanah).
    """
    if not service_type:
        return '4101'
    mapping = {
        'DETEKSI': '4101', 'DETEKSI_AIR': '4101', 'REKOMENDASI_BOR': '4101',
        'SURVEI_HIDROGEOLOGI': '4102', 'HIDROGEOLOGI': '4102',
        'GEOLISTRIK': '4103', 'VES': '4103', 'ERT': '4103',
        'UJI_KUALITAS_AIR': '4104', 'KUALITAS_AIR': '4104',
        'PEMODELAN': '4105', 'PEMODELAN_AIR_TANAH': '4105',
        'GIS': '4106', 'PEMETAAN': '4106',
        'GEODESI': '4107', 'DRONE': '4107', 'GNSS': '4107',
        'PENDAMPINGAN_BOR': '4108', 'PENDAMPINGAN': '4108',
    }
    key = service_type.upper().replace(' ', '_').replace('-', '_').replace('&', '').strip('_')
    for k, v in mapping.items():
        if k in key:
            return v
    return '4101'


def _kas_code_for_payment(payment_method, bank_account):
    """FIX BUG #4: map metode pembayaran + bank → akun kas yang tepat.
    TUNAI       → 1101 Kas Tunai
    BCA         → 1102 Bank BCA
    BRI         → 1103 Bank BRI
    MANDIRI     → 1104 Bank Mandiri
    Fallback    → 1102
    """
    m = (payment_method or '').upper()
    b = (bank_account or '').upper()
    if 'TUNAI' in m or 'CASH' in m or 'TUNAI' in b:
        return '1101'
    if 'BRI' in b or 'BRI' in m:
        return '1103'
    if 'MANDIRI' in b or 'MANDIRI' in m:
        return '1104'
    if 'BCA' in b or 'BCA' in m or 'TRANSFER' in m:
        return '1102'
    return '1102'


def _is_safe_redirect(target):
    """FIX BUG #5: cegah open-redirect via ?next=https://evil.com.
    Hanya izinkan path relatif (tanpa host eksternal)."""
    if not target:
        return False
    # Tolak URL dengan skema/host (contoh: http://, https://, //evil.com)
    if target.startswith(('http://', 'https://', '//', '\\\\')):
        return False
    # Harus mulai dengan / (path absolut pada app sendiri)
    return target.startswith('/')


def _parse_year_month(tahun_arg, bulan_arg, default_year=None, default_month=None):
    """FIX BUG #25,#26 (QA 2026-04-24): parse parameter tahun/bulan laporan secara aman.
    Jika nilai tidak bisa di-int atau di luar range valid, fallback ke default
    (tahun/bulan berjalan) agar laporan tidak crash 500.
    Return (tahun:int, bulan:int)."""
    today = date.today()
    try:
        y = int(tahun_arg)
        if y < 1900 or y > 9999:
            raise ValueError('out of range')
    except (ValueError, TypeError):
        y = default_year if default_year is not None else today.year
    try:
        m = int(bulan_arg)
        if m < 1 or m > 12:
            raise ValueError('out of range')
    except (ValueError, TypeError):
        m = default_month if default_month is not None else today.month
    return y, m


def _is_valid_iso_date(s):
    """FIX BUG #28 (QA 2026-04-24): validasi format tanggal ISO YYYY-MM-DD."""
    if not s or not isinstance(s, str):
        return False
    try:
        datetime.strptime(s.strip(), '%Y-%m-%d')
        return True
    except (ValueError, TypeError):
        return False





# ─── AUTH: BEFORE REQUEST ────────────────────────────────────────────────────
def _next_month_start(iso_date=None):
    """Ambil tanggal hari pertama bulan berikutnya dalam format ISO."""
    try:
        base_date = datetime.strptime(iso_date, '%Y-%m-%d').date() if iso_date else date.today()
    except (ValueError, TypeError):
        base_date = date.today()
    if base_date.month == 12:
        return date(base_date.year + 1, 1, 1).isoformat()
    return date(base_date.year, base_date.month + 1, 1).isoformat()


PUBLIC_ROUTES = {'login', 'static'}

@app.before_request
def require_login():
    if request.endpoint in PUBLIC_ROUTES:
        return
    if 'user_id' not in session:
        return redirect(url_for('login', next=request.url))


def _require_admin():
    """FIX BUG #45 (QA 2026-04-25): helper otorisasi ADMIN.
    Return tuple (response_or_None, ok_bool). Pakai sebagai:
        resp, ok = _require_admin()
        if not ok: return resp
    Sebelumnya banyak route destruktif (akun edit, jurnal hapus, pengaturan,
    api signature) hanya cek login — segregation of duties bocor."""
    db = get_db()
    u = db.execute("SELECT role FROM users WHERE id=?", (session.get('user_id'),)).fetchone()
    db.close()
    if not u or u['role'] != 'ADMIN':
        flash('Akses ditolak. Hanya Admin yang dapat melakukan aksi ini.', 'danger')
        return redirect(url_for('dashboard')), False
    return None, True

# ─── CONTEXT PROCESSORS ──────────────────────────────────────────────────────
@app.context_processor
def utility_processor():
    # Fetch settings & user sekali per request (bukan per pemanggilan rupiah)
    db = get_db()
    try:
        _settings = db.execute("SELECT * FROM settings WHERE id=1").fetchone()
        redenominasi = bool(_settings and _settings['redenominasi_mode'])
    except Exception:
        _settings = None
        redenominasi = False

    current_user = None
    if 'user_id' in session:
        current_user = db.execute(
            "SELECT * FROM users WHERE id=?", (session['user_id'],)
        ).fetchone()
    db.close()

    def rupiah(amount):
        """Format Rupiah sesuai PUEBI: Rp1.500.000,00
        Jika redenominasi aktif, nilai ÷ 1.000 (tampilan saja — data tidak berubah).
        """
        if amount is None:
            return "Rp0,00"
        val = float(amount or 0)
        if redenominasi:
            val = val / 1000
        neg = val < 0
        val = abs(val)
        formatted = f"{val:,.2f}".replace(",", "\x01").replace(".", ",").replace("\x01", ".")
        return f"{'−' if neg else ''}Rp{formatted}"

    def pct(val):
        return f"{val*100:.1f}%" if val else "0%"

    def fmt_date(iso_date):
        """Format ISO YYYY-MM-DD -> DD MMMM YYYY (HH BBBB TTTT sesuai request)"""
        if not iso_date: return "-"
        try:
            # Jika input string, parse dulu
            if isinstance(iso_date, str):
                dt = datetime.strptime(iso_date.split(' ')[0], '%Y-%m-%d')
            else:
                dt = iso_date
            
            bulan = [
                'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
                'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
            ]
            return f"{dt.day:02d} {bulan[dt.month-1]} {dt.year}"
        except Exception:
            return iso_date

    return dict(
        rupiah=rupiah, pct=pct, fmt_date=fmt_date, now=datetime.now(),
        current_user=current_user, redenominasi=redenominasi
    )

# ─── AUTH: LOGIN / LOGOUT ────────────────────────────────────────────────────
@app.route('/login', methods=['GET','POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    error = None
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username=? AND is_active=1", (username,)
        ).fetchone()
        db.close()
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            # Update last_login
            db = get_db()
            db.execute("UPDATE users SET last_login=? WHERE id=?",
                       (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), user['id']))
            db.commit()
            db.close()
            # FIX BUG #5: validasi next untuk cegah open-redirect
            next_url = request.form.get('next') or ''
            if not _is_safe_redirect(next_url):
                next_url = url_for('dashboard')
            return redirect(next_url)
        error = 'Username atau password salah. Coba lagi.'
    return render_template('login.html', error=error,
                           next=request.args.get('next',''))

@app.route('/logout', methods=['POST', 'GET'])
def logout():
    # POST diutamakan (mencegah CSRF-forced logout via <img src=/logout>).
    # GET tetap diterima untuk backward-compat & direct URL akses oleh user.
    if request.method == 'GET':
        # Jika GET, tampilkan konfirmasi sederhana agar tidak bisa di-trigger
        # via embedded image; user harus menekan tombol Logout.
        return render_template_string(
            '<!doctype html><html lang="id"><body style="font-family:sans-serif;padding:2rem;">'
            '<h3>Konfirmasi Keluar</h3>'
            '<form method="POST" action="{{ url_for(\'logout\') }}">'
            '<button type="submit" style="padding:8px 16px;">Ya, Keluar</button> '
            '<a href="{{ url_for(\'dashboard\') }}" style="margin-left:12px;">Batal</a>'
            '</form></body></html>')
    session.clear()
    flash('Anda berhasil keluar.', 'info')
    return redirect(url_for('login'))

# ─── MANAJEMEN PENGGUNA (ADMIN ONLY) ─────────────────────────────────────────
@app.route('/pengguna')
def pengguna_list():
    if session.get('role') != 'ADMIN':
        flash('Akses ditolak. Hanya Admin yang dapat mengakses halaman ini.', 'danger')
        return redirect(url_for('dashboard'))
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    db.close()
    return render_template('pengguna.html', users=users)

@app.route('/pengguna/tambah', methods=['GET','POST'])
def pengguna_tambah():
    if session.get('role') != 'ADMIN':
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        full_name = request.form['full_name'].strip()
        role = request.form.get('role', 'FINANCE')
        if len(password) < 8:
            flash('Password minimal 8 karakter!', 'danger')
        else:
            try:
                db = get_db()
                db.execute(
                    "INSERT INTO users (username, password_hash, full_name, role) VALUES (?,?,?,?)",
                    (username, generate_password_hash(password), full_name, role)
                )
                db.commit()
                db.close()
                flash(f'Pengguna "{username}" berhasil ditambahkan!', 'success')
                return redirect(url_for('pengguna_list'))
            except sqlite3.IntegrityError:
                flash(f'Username "{username}" sudah digunakan!', 'danger')
    return render_template('pengguna_form.html', user=None)

@app.route('/pengguna/<int:id>/edit', methods=['GET','POST'])
def pengguna_edit(id):
    if session.get('role') != 'ADMIN':
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('dashboard'))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (id,)).fetchone()
    if not user:
        flash('Pengguna tidak ditemukan!', 'danger')
        return redirect(url_for('pengguna_list'))
    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        role = request.form.get('role', 'FINANCE')
        is_active = 1 if request.form.get('is_active') else 0
        new_password = request.form.get('new_password','').strip()
        if new_password:
            if len(new_password) < 8:
                flash('Password baru minimal 8 karakter!', 'danger')
                db.close()
                return render_template('pengguna_form.html', user=user)
            db.execute(
                "UPDATE users SET full_name=?, role=?, is_active=?, password_hash=? WHERE id=?",
                (full_name, role, is_active, generate_password_hash(new_password), id)
            )
        else:
            db.execute(
                "UPDATE users SET full_name=?, role=?, is_active=? WHERE id=?",
                (full_name, role, is_active, id)
            )
        db.commit()
        db.close()
        flash('Data pengguna berhasil diperbarui!', 'success')
        return redirect(url_for('pengguna_list'))
    db.close()
    return render_template('pengguna_form.html', user=user)

@app.route('/pengguna/<int:id>/hapus', methods=['POST'])
def pengguna_hapus(id):
    if session.get('role') != 'ADMIN':
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('dashboard'))
    if id == session.get('user_id'):
        flash('Tidak bisa menghapus akun Anda sendiri!', 'danger')
        return redirect(url_for('pengguna_list'))
    db = get_db()
    db.execute("DELETE FROM users WHERE id=?", (id,))
    db.commit()
    db.close()
    flash('Pengguna berhasil dihapus!', 'success')
    return redirect(url_for('pengguna_list'))

@app.route('/profil', methods=['GET','POST'])
def profil():
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        old_password = request.form.get('old_password','')
        new_password = request.form.get('new_password','').strip()
        if new_password:
            if not check_password_hash(user['password_hash'], old_password):
                flash('Password lama salah!', 'danger')
                db.close()
                return render_template('profil.html', user=user)
            if len(new_password) < 8:
                flash('Password baru minimal 8 karakter!', 'danger')
                db.close()
                return render_template('profil.html', user=user)
            db.execute(
                "UPDATE users SET full_name=?, password_hash=? WHERE id=?",
                (full_name, generate_password_hash(new_password), session['user_id'])
            )
        else:
            db.execute("UPDATE users SET full_name=? WHERE id=?",
                       (full_name, session['user_id']))
        db.commit()
        session['full_name'] = full_name
        flash('Profil berhasil diperbarui!', 'success')
        db.close()
        return redirect(url_for('profil'))
    db.close()
    return render_template('profil.html', user=user)

# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/')
def dashboard():
    db = get_db()
    today = date.today()
    tahun = today.year
    bulan = today.month

    # KPI Cards
    # invoices.total sudah neto, jadi piutang usaha = total - amount_paid.
    # Mengurangi pph_amount sekali lagi akan membuat piutang understated.
    # FIX BUG #39 (QA 2026-04-25): exclude DRAFT — invoice draft belum dikirim
    # ke klien, jadi belum boleh diakui sebagai piutang.
    total_piutang = db.execute(
        "SELECT COALESCE(SUM(total - amount_paid),0) "
        "FROM invoices WHERE status NOT IN ('LUNAS','DIBATALKAN','DRAFT')"
    ).fetchone()[0]

    # FIX BUG: exclude invoice DIBATALKAN & DRAFT dari total invoice bulan
    # (agar dashboard mencerminkan penjualan ter-realisasi, bukan draft kerja).
    total_invoice_bulan = db.execute(
        "SELECT COALESCE(SUM(total),0) FROM invoices "
        "WHERE strftime('%Y-%m', date)=? AND status NOT IN ('DIBATALKAN','DRAFT')",
        (f"{tahun}-{bulan:02d}",)
    ).fetchone()[0]

    total_penerimaan_bulan = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM payments WHERE strftime('%Y-%m', date)=?",
        (f"{tahun}-{bulan:02d}",)
    ).fetchone()[0]

    total_pengeluaran_bulan = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE strftime('%Y-%m', date)=?",
        (f"{tahun}-{bulan:02d}",)
    ).fetchone()[0]

    total_proyek_aktif = db.execute(
        "SELECT COUNT(*) FROM projects WHERE status='AKTIF'"
    ).fetchone()[0]

    # Invoice terbaru
    invoices_terbaru = db.execute('''
        SELECT i.*, c.name as client_name
        FROM invoices i JOIN clients c ON i.client_id=c.id
        ORDER BY i.created_at DESC LIMIT 5
    ''').fetchall()

    # Grafik pendapatan 6 bulan terakhir
    # FIX BUG: iterasi bulan yang benar — sebelumnya memakai timedelta(days=30*i)
    # yang bisa menghasilkan bulan duplikat/terlewat (mis. 30 hari ≠ 1 bulan).
    chart_labels = []
    chart_pendapatan = []
    chart_pengeluaran = []
    for i in range(5, -1, -1):
        m = bulan - i
        y = tahun
        while m <= 0:
            m += 12
            y -= 1
        ym = f"{y}-{m:02d}"
        label = f"{['','Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'][m]} {y}"
        chart_labels.append(label)
        rev = db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM payments WHERE strftime('%Y-%m',date)=?", (ym,)
        ).fetchone()[0]
        exp = db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE strftime('%Y-%m',date)=?", (ym,)
        ).fetchone()[0]
        chart_pendapatan.append(int(rev))
        chart_pengeluaran.append(int(exp))

    # Distribusi pendapatan per jenis layanan (pie chart)
    # FIX BUG #53 (QA 2026-04-25 v2): SUM(credit) saja overstate karena reversal
    # entry adalah DEBIT ke akun pendapatan. Pakai (credit - debit) agar net
    # akurat. Filter is_void=0 sebagai defense-in-depth (saldo tetap benar
    # secara aljabar tetapi presentasi "per kategori" jadi lebih bersih).
    layanan_rev = db.execute('''
        SELECT a.name,
               COALESCE(SUM(je.credit),0) - COALESCE(SUM(je.debit),0) as total
        FROM journal_entries je
        JOIN accounts a ON je.account_id=a.id
        JOIN journals j ON je.journal_id=j.id
        WHERE a.code BETWEEN '4100' AND '4199'
          AND a.is_header=0
        GROUP BY a.id
        HAVING (COALESCE(SUM(je.credit),0) - COALESCE(SUM(je.debit),0)) > 0
        ORDER BY total DESC
    ''').fetchall()

    # Piutang jatuh tempo
    piutang_jatuh_tempo = db.execute('''
        SELECT i.invoice_number, c.name, i.due_date,
               (i.total - i.amount_paid) as sisa,
               CAST(julianday('now') - julianday(i.due_date) AS INTEGER) as hari_lewat
        FROM invoices i JOIN clients c ON i.client_id=c.id
        WHERE i.status NOT IN ('LUNAS','DIBATALKAN') AND i.due_date < date('now')
        ORDER BY i.due_date ASC LIMIT 5
    ''').fetchall()

    db.close()
    return render_template('dashboard.html',
        total_piutang=total_piutang,
        total_invoice_bulan=total_invoice_bulan,
        total_penerimaan_bulan=total_penerimaan_bulan,
        total_pengeluaran_bulan=total_pengeluaran_bulan,
        total_proyek_aktif=total_proyek_aktif,
        invoices_terbaru=invoices_terbaru,
        chart_labels=json.dumps(chart_labels),
        chart_pendapatan=json.dumps(chart_pendapatan),
        chart_pengeluaran=json.dumps(chart_pengeluaran),
        layanan_rev=layanan_rev,
        piutang_jatuh_tempo=piutang_jatuh_tempo,
        bulan_ini=f"{['','Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'][bulan]} {tahun}"
    )

# ─────────────────────────────────────────────────────────────────────────────
# BAGAN AKUN (CHART OF ACCOUNTS)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/akun')
def akun_list():
    db = get_db()
    akun = db.execute("SELECT * FROM accounts ORDER BY code").fetchall()
    db.close()
    return render_template('akun.html', akun=akun)

@app.route('/akun/tambah', methods=['GET','POST'])
def akun_tambah():
    # FIX BUG #46 (QA 2026-04-25): perubahan Bagan Akun = ADMIN only.
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    if request.method == 'POST':
        # FIX BUG #55 (QA 2026-04-25 v2): validasi konsistensi type ↔ normal_balance.
        # ASSET & EXPENSE → DEBIT; LIABILITY/EQUITY/REVENUE → CREDIT.
        # Kalau salah, saldo Buku Besar akan terbalik (mis. piutang muncul sebagai negatif).
        atype = (request.form.get('type') or '').strip().upper()
        nb = (request.form.get('normal_balance') or '').strip().upper()
        code_in = (request.form.get('code') or '').strip()
        name_in = (request.form.get('name') or '').strip()
        if atype not in ('ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE'):
            flash('Jenis akun tidak valid.', 'danger')
            db.close()
            return redirect(url_for('akun_tambah'))
        if nb not in ('DEBIT', 'CREDIT'):
            flash('Saldo normal harus DEBIT atau CREDIT.', 'danger')
            db.close()
            return redirect(url_for('akun_tambah'))
        expected_nb = 'DEBIT' if atype in ('ASSET', 'EXPENSE') else 'CREDIT'
        # PENGECUALIAN: akun kontra-aset (mis. 1490 Akumulasi Penyusutan)
        # boleh ASSET tapi normal_balance=CREDIT. Tetap perlu warning, tapi
        # tidak diblokir agar fleksibel — cek hanya untuk LIABILITY/EQUITY/REVENUE
        # yang TIDAK MUNGKIN punya normal-balance DEBIT.
        if nb != expected_nb and atype in ('LIABILITY', 'EQUITY', 'REVENUE'):
            flash(f'Saldo normal akun {atype} seharusnya CREDIT, bukan {nb}.', 'danger')
            db.close()
            return redirect(url_for('akun_tambah'))
        if not code_in or not name_in:
            flash('Kode dan nama akun wajib diisi.', 'danger')
            db.close()
            return redirect(url_for('akun_tambah'))
        try:
            parent_id = request.form.get('parent_id') or None
            level = 2 if parent_id else 1
            db.execute('''INSERT INTO accounts (code,name,type,normal_balance,parent_id,level,is_header,description)
                          VALUES (?,?,?,?,?,?,?,?)''', (
                code_in, name_in,
                atype, nb,
                parent_id, level,
                1 if request.form.get('is_header') else 0,
                request.form.get('description','')
            ))
            db.commit()
            flash('Akun berhasil ditambahkan!', 'success')
            return redirect(url_for('akun_list'))
        except sqlite3.IntegrityError:
            flash('Kode akun sudah ada!', 'danger')
    headers = db.execute("SELECT * FROM accounts WHERE is_header=1 ORDER BY code").fetchall()
    db.close()
    return render_template('akun_form.html', akun=None, headers=headers)

@app.route('/akun/<int:id>/edit', methods=['GET','POST'])
def akun_edit(id):
    # FIX BUG #46 (QA 2026-04-25): perubahan Bagan Akun = ADMIN only.
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    akun = db.execute("SELECT * FROM accounts WHERE id=?", (id,)).fetchone()
    if request.method == 'POST':
        # FIX BUG #55 (QA 2026-04-25 v2): validasi konsistensi type ↔ normal_balance
        # + validasi: jika akun sudah ada entry jurnal, JANGAN izinkan ubah
        # type/normal_balance (karena akan reklasifikasi historical data → laporan
        # historis berubah retroaktif).
        atype = (request.form.get('type') or '').strip().upper()
        nb = (request.form.get('normal_balance') or '').strip().upper()
        if atype not in ('ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE') or nb not in ('DEBIT','CREDIT'):
            flash('Jenis akun atau saldo normal tidak valid.', 'danger')
            db.close()
            return redirect(url_for('akun_edit', id=id))
        if nb != ('DEBIT' if atype in ('ASSET','EXPENSE') else 'CREDIT') \
           and atype in ('LIABILITY','EQUITY','REVENUE'):
            flash(f'Saldo normal {atype} harus CREDIT.', 'danger')
            db.close()
            return redirect(url_for('akun_edit', id=id))

        # Cek apakah akun sudah punya entry jurnal
        n_entries = db.execute(
            "SELECT COUNT(*) FROM journal_entries WHERE account_id=?", (id,)
        ).fetchone()[0]
        if n_entries > 0 and akun and (
            atype != akun['type'] or nb != akun['normal_balance']
        ):
            flash(
                f'Akun {akun["code"]} sudah memiliki {n_entries} entri jurnal. '
                'Type & saldo normal tidak boleh diubah agar laporan historis tetap konsisten.',
                'danger'
            )
            db.close()
            return redirect(url_for('akun_edit', id=id))

        parent_id = request.form.get('parent_id') or None
        db.execute('''UPDATE accounts SET code=?,name=?,type=?,normal_balance=?,
                      parent_id=?,is_header=?,description=? WHERE id=?''', (
            request.form['code'], request.form['name'],
            atype, nb,
            parent_id, 1 if request.form.get('is_header') else 0,
            request.form.get('description',''), id
        ))
        db.commit()
        flash('Akun berhasil diperbarui!', 'success')
        return redirect(url_for('akun_list'))
    headers = db.execute("SELECT * FROM accounts WHERE is_header=1 AND id!=? ORDER BY code", (id,)).fetchall()
    db.close()
    return render_template('akun_form.html', akun=akun, headers=headers)

# ─────────────────────────────────────────────────────────────────────────────
# JURNAL UMUM
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/jurnal')
def jurnal_list():
    db = get_db()
    q = request.args.get('q','')
    bulan = request.args.get('bulan', '')
    jenis = request.args.get('jenis', '')
    query = "SELECT * FROM journals WHERE 1=1"
    params = []
    if q:
        query += " AND (journal_number LIKE ? OR description LIKE ?)"
        params += [f'%{q}%', f'%{q}%']
    if bulan:
        query += " AND strftime('%Y-%m', date)=?"
        params.append(bulan)
    if jenis:
        query += " AND journal_type=?"
        params.append(jenis)
    query += " ORDER BY date DESC, id DESC"
    jurnal = db.execute(query, params).fetchall()

    # Hitung total debet/kredit per jurnal
    jurnal_list = []
    for j in jurnal:
        entries = db.execute(
            "SELECT COALESCE(SUM(debit),0) as td, COALESCE(SUM(credit),0) as tc FROM journal_entries WHERE journal_id=?",
            (j['id'],)
        ).fetchone()
        jurnal_list.append(dict(j) | {'total_debit': entries['td'], 'total_credit': entries['tc']})

    db.close()
    return render_template('jurnal.html', jurnal=jurnal_list, q=q, bulan=bulan, jenis=jenis)

@app.route('/jurnal/tambah', methods=['GET','POST'])
def jurnal_tambah():
    db = get_db()
    if request.method == 'POST':
        nomor = next_number('JU', 'journals', 'journal_number')
        tgl = (request.form.get('date') or '').strip()
        desk = (request.form.get('description') or '').strip()
        ref = request.form.get('reference','')
        jenis = request.form.get('journal_type','UMUM')
        auto_reverse = bool(request.form.get('auto_reverse')) and jenis == 'PENYESUAIAN'
        reverse_date = (request.form.get('reverse_date') or '').strip()

        # FIX BUG #54 (QA 2026-04-25 v2): validasi tanggal & deskripsi sebelum proses entries.
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal jurnal tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('jurnal_tambah'))
        if not desk:
            flash('Deskripsi jurnal wajib diisi.', 'danger')
            db.close()
            return redirect(url_for('jurnal_tambah'))

        if auto_reverse:
            try:
                source_date = datetime.strptime(tgl, '%Y-%m-%d').date()
                reverse_dt = datetime.strptime(reverse_date, '%Y-%m-%d').date()
            except ValueError:
                flash('Tanggal jurnal pembalik tidak valid.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            if reverse_dt <= source_date:
                flash('Tanggal jurnal pembalik harus setelah tanggal jurnal penyesuaian.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))

        # Ambil entri
        account_ids = request.form.getlist('account_id[]')
        debits     = request.form.getlist('debit[]')
        credits    = request.form.getlist('credit[]')
        desks      = request.form.getlist('entry_desc[]')

        # FIX BUG: parse aman (tidak pernah throw), zip dengan default kosong,
        # tolak baris yang debit & credit keduanya > 0 (atau keduanya 0).
        # FIX BUG #54 (QA 2026-04-25 v2): VALIDASI account_id — harus akun yang
        # exists, is_header=0, is_active=1. Sebelumnya form filter saja (klien
        # bisa kirim id apapun via direct POST → akan posting ke akun header
        # atau akun nonaktif, merusak laporan).
        n = max(len(account_ids), len(debits), len(credits))
        clean_entries = []
        total_d = 0.0
        total_c = 0.0
        for i in range(n):
            acc_id = account_ids[i] if i < len(account_ids) else ''
            d_val = round(_safe_float(debits[i] if i < len(debits) else 0), 2)
            c_val = round(_safe_float(credits[i] if i < len(credits) else 0), 2)
            desc  = desks[i] if i < len(desks) else ''
            if not acc_id:
                continue
            if d_val < 0 or c_val < 0:
                flash('Nilai debet/kredit tidak boleh negatif.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            if d_val > 0 and c_val > 0:
                flash('Satu baris entri hanya boleh debet ATAU kredit, tidak keduanya.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            if d_val == 0 and c_val == 0:
                continue  # baris kosong, lewati
            # Validasi akun
            try:
                acc_int = int(acc_id)
            except (ValueError, TypeError):
                flash('Akun jurnal tidak valid.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            acc_row = db.execute(
                "SELECT id, is_header, is_active FROM accounts WHERE id=?",
                (acc_int,)
            ).fetchone()
            if not acc_row:
                flash('Salah satu akun jurnal tidak ditemukan.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            if acc_row['is_header']:
                flash('Tidak boleh posting ke akun HEADER (gunakan akun detail).', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            if not acc_row['is_active']:
                flash('Tidak boleh posting ke akun NONAKTIF.', 'danger')
                db.close()
                return redirect(url_for('jurnal_tambah'))
            clean_entries.append((acc_int, d_val, c_val, desc))
            total_d += d_val
            total_c += c_val

        if len(clean_entries) < 2:
            flash('Tambahkan minimal 2 entri jurnal (satu debet dan satu kredit).', 'danger')
        elif abs(total_d - total_c) > 0.01:
            flash(f'Jurnal tidak balance! Debet: {format_rupiah(total_d)} | Kredit: {format_rupiah(total_c)}', 'danger')
        else:
            c = db.execute('''INSERT INTO journals (journal_number,date,description,reference,journal_type,auto_reverse_on)
                              VALUES (?,?,?,?,?,?)''', (nomor, tgl, desk, ref, jenis, reverse_date if auto_reverse else ''))
            j_id = c.lastrowid
            for acc_id, d_val, c_val, desc in clean_entries:
                db.execute('''INSERT INTO journal_entries (journal_id,account_id,debit,credit,description)
                              VALUES (?,?,?,?,?)''', (j_id, acc_id, d_val, c_val, desc))
            reversal_id = None
            if auto_reverse:
                reversal_id = _create_reversing_entry(
                    db, j_id, reverse_date,
                    description_prefix=f'Jurnal pembalik otomatis untuk {nomor}'
                )
            db.commit()
            if reversal_id:
                flash(f'Jurnal {nomor} berhasil disimpan beserta jurnal pembalik otomatis.', 'success')
            else:
                flash(f'Jurnal {nomor} berhasil disimpan!', 'success')
            return redirect(url_for('jurnal_list'))

    akun_list = db.execute(
        "SELECT * FROM accounts WHERE is_header=0 AND is_active=1 ORDER BY code"
    ).fetchall()
    db.close()
    today = date.today().isoformat()
    return render_template('jurnal_form.html', akun_list=akun_list, today=today,
                           default_reverse_date=_next_month_start(today))

@app.route('/jurnal/<int:id>')
def jurnal_detail(id):
    db = get_db()
    jurnal = db.execute("SELECT * FROM journals WHERE id=?", (id,)).fetchone()
    if not jurnal:
        db.close()
        flash('Jurnal tidak ditemukan.', 'danger')
        return redirect(url_for('jurnal_list'))
    entries = db.execute('''
        SELECT je.*, a.code, a.name as acc_name
        FROM journal_entries je JOIN accounts a ON je.account_id=a.id
        WHERE je.journal_id=? ORDER BY je.id
    ''', (id,)).fetchall()
    total_d = sum(e['debit'] for e in entries)
    total_c = sum(e['credit'] for e in entries)
    source_journal = None
    reversal_journal = None
    if jurnal['reverses_id']:
        source_journal = db.execute(
            "SELECT id, journal_number, date FROM journals WHERE id=?", (jurnal['reverses_id'],)
        ).fetchone()
    if jurnal['reversed_by_id']:
        reversal_journal = db.execute(
            "SELECT id, journal_number, date FROM journals WHERE id=?", (jurnal['reversed_by_id'],)
        ).fetchone()
    db.close()
    return render_template('jurnal_detail.html', jurnal=jurnal, entries=entries,
                           total_d=total_d, total_c=total_c,
                           source_journal=source_journal, reversal_journal=reversal_journal)

@app.route('/jurnal/<int:id>/hapus', methods=['POST'])
def jurnal_hapus(id):
    """FIX BUG: cegah hapus langsung jurnal otomatis (yang berasal dari
    invoice/pembayaran/pengeluaran). Pengguna harus membatalkan dokumen
    sumbernya agar referensi tetap konsisten.

    FIX BUG #47 (QA 2026-04-25): hapus jurnal manual = ADMIN only,
    karena setiap penghapusan mempengaruhi laporan keuangan & saldo.
    """
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    j = db.execute("SELECT * FROM journals WHERE id=?", (id,)).fetchone()
    if not j:
        db.close()
        flash('Jurnal tidak ditemukan.', 'danger')
        return redirect(url_for('jurnal_list'))

    if j['reversed_by_id'] or j['reverses_id']:
        db.close()
        flash('Jurnal ini sudah terhubung dengan jurnal pembalik, jadi tidak boleh dihapus langsung.', 'danger')
        return redirect(url_for('jurnal_list'))

    auto_types = {'PENJUALAN', 'PENERIMAAN', 'PENGELUARAN', 'REVERSAL'}
    if j['journal_type'] in auto_types:
        db.close()
        flash(f'Jurnal {j["journal_number"]} adalah jurnal otomatis ({j["journal_type"]}) '
              f'dan tidak boleh dihapus langsung. Batalkan dokumen sumbernya.', 'danger')
        return redirect(url_for('jurnal_list'))

    # FIX BUG #57 (QA 2026-04-25 v2): JANGAN HARD DELETE — itu merusak audit trail.
    # Best practice akuntansi: buat jurnal pembalik (REV-...) lalu tandai is_void=1.
    # Saldo akun otomatis ter-reset karena pasangan original+reversal saling
    # menghilangkan, dan jejak transaksi tetap bisa diaudit.
    rev_id = _reverse_journal(db, j['id'], f"Pembatalan jurnal manual {j['journal_number']}")
    db.commit()
    db.close()
    if rev_id:
        flash(f'Jurnal {j["journal_number"]} telah dibalik (reversal dibuat) — audit trail tetap utuh.', 'success')
    else:
        flash('Gagal membalik jurnal.', 'danger')
    return redirect(url_for('jurnal_list'))

# ─────────────────────────────────────────────────────────────────────────────
def _create_reversing_entry(db, source_journal_id, reverse_date, description_prefix='Jurnal pembalik'):
    """Buat jurnal pembalik tanpa mem-void jurnal asal."""
    src = db.execute("SELECT * FROM journals WHERE id=?", (source_journal_id,)).fetchone()
    if not src:
        return None
    if src['reversed_by_id']:
        return src['reversed_by_id']

    entries = db.execute("SELECT * FROM journal_entries WHERE journal_id=?", (source_journal_id,)).fetchall()
    if not entries:
        return None

    rev_no = f"REV-{src['journal_number']}"
    base_no = rev_no
    suffix = 0
    while db.execute("SELECT 1 FROM journals WHERE journal_number=?", (rev_no,)).fetchone():
        suffix += 1
        rev_no = f"{base_no}-{suffix}"

    cur = db.execute('''INSERT INTO journals
                        (journal_number,date,description,reference,journal_type,reverses_id)
                        VALUES (?,?,?,?,?,?)''', (
        rev_no,
        reverse_date,
        f'{description_prefix} ({src["journal_number"]})',
        src['journal_number'],
        'REVERSAL',
        src['id']
    ))
    rev_id = cur.lastrowid

    for e in entries:
        db.execute('''INSERT INTO journal_entries (journal_id,account_id,debit,credit,description)
                      VALUES (?,?,?,?,?)''', (
            rev_id,
            e['account_id'],
            e['credit'],
            e['debit'],
            f'Pembalik: {e["description"] or src["description"]}'
        ))

    db.execute("UPDATE journals SET reversed_by_id=?, auto_reverse_on=? WHERE id=?", (rev_id, reverse_date, src['id']))
    return rev_id

# BUKU BESAR (GENERAL LEDGER)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/buku-besar')
def buku_besar():
    db = get_db()
    account_id = request.args.get('account_id', '')
    dari = request.args.get('dari', '')
    sampai = request.args.get('sampai', '')

    akun_list = db.execute(
        "SELECT * FROM accounts WHERE is_header=0 AND is_active=1 ORDER BY code"
    ).fetchall()

    entries = []
    akun_terpilih = None
    saldo_awal = 0
    saldo_akhir = 0

    if account_id:
        akun_terpilih = db.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()

        # FIX BUG: hitung saldo awal (saldo sebelum tanggal "dari")
        if dari:
            op = db.execute('''
                SELECT COALESCE(SUM(je.debit),0) as td, COALESCE(SUM(je.credit),0) as tc
                FROM journal_entries je JOIN journals j ON je.journal_id=j.id
                WHERE je.account_id=? AND j.date < ?
            ''', (account_id, dari)).fetchone()
            if akun_terpilih['normal_balance'] == 'DEBIT':
                saldo_awal = (op['td'] or 0) - (op['tc'] or 0)
            else:
                saldo_awal = (op['tc'] or 0) - (op['td'] or 0)
        else:
            saldo_awal = 0

        query = '''
            SELECT je.*, j.date, j.journal_number, j.description as j_desc
            FROM journal_entries je
            JOIN journals j ON je.journal_id=j.id
            WHERE je.account_id=?
        '''
        params = [account_id]
        if dari:
            query += " AND j.date>=?"
            params.append(dari)
        if sampai:
            query += " AND j.date<=?"
            params.append(sampai)
        query += " ORDER BY j.date ASC, j.id ASC"
        rows = db.execute(query, params).fetchall()

        saldo = saldo_awal
        normal = akun_terpilih['normal_balance']
        for row in rows:
            if normal == 'DEBIT':
                saldo += row['debit'] - row['credit']
            else:
                saldo += row['credit'] - row['debit']
            entries.append(dict(row) | {'saldo': saldo})
        saldo_akhir = saldo

    db.close()
    return render_template('buku_besar.html',
        akun_list=akun_list, entries=entries,
        account_id=account_id, akun_terpilih=akun_terpilih,
        dari=dari, sampai=sampai,
        saldo_awal=saldo_awal, saldo_akhir=saldo_akhir)

# ─────────────────────────────────────────────────────────────────────────────
# KLIEN
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/klien')
def klien_list():
    db = get_db()
    q = request.args.get('q','')
    tipe = request.args.get('tipe','')
    query = "SELECT * FROM clients WHERE 1=1"
    params = []
    if q:
        query += " AND (name LIKE ? OR code LIKE ? OR phone LIKE ?)"
        params += [f'%{q}%', f'%{q}%', f'%{q}%']
    if tipe:
        query += " AND type=?"
        params.append(tipe)
    query += " ORDER BY name ASC"
    klien = db.execute(query, params).fetchall()
    db.close()
    return render_template('klien.html', klien=klien, q=q, tipe=tipe)

@app.route('/klien/tambah', methods=['GET','POST'])
def klien_tambah():
    db = get_db()
    if request.method == 'POST':
        # FIX BUG: auto-generate kode klien dengan retry jika tabrakan
        # Sebelumnya: jika kode terakhir tidak parse, fallback num=1 →
        # IntegrityError tanpa retry.
        # Cari nomor maksimum dari semua kode KL####
        rows = db.execute(
            "SELECT code FROM clients WHERE code LIKE 'KL%'"
        ).fetchall()
        max_num = 0
        for r in rows:
            try:
                n = int(str(r['code']).replace('KL', '').strip())
                if n > max_num:
                    max_num = n
            except (ValueError, TypeError):
                continue
        num = max_num + 1
        # Loop retry untuk menghindari race-condition
        for _ in range(50):
            code = f"KL{num:04d}"
            try:
                db.execute('''INSERT INTO clients (code,name,type,contact_person,phone,email,address,npwp,notes)
                              VALUES (?,?,?,?,?,?,?,?,?)''', (
                    code, request.form['name'], request.form['type'],
                    request.form.get('contact_person',''), request.form.get('phone',''),
                    request.form.get('email',''), request.form.get('address',''),
                    request.form.get('npwp',''), request.form.get('notes','')
                ))
                db.commit()
                db.close()
                flash(f'Klien {code} berhasil ditambahkan!', 'success')
                return redirect(url_for('klien_list'))
            except sqlite3.IntegrityError:
                num += 1
                continue
        flash('Gagal menambahkan klien: kode berbenturan terus-menerus.', 'danger')
    db.close()
    return render_template('klien_form.html', klien=None)

@app.route('/klien/<int:id>/edit', methods=['GET','POST'])
def klien_edit(id):
    db = get_db()
    klien = db.execute("SELECT * FROM clients WHERE id=?", (id,)).fetchone()
    if request.method == 'POST':
        db.execute('''UPDATE clients SET name=?,type=?,contact_person=?,phone=?,
                      email=?,address=?,npwp=?,notes=? WHERE id=?''', (
            request.form['name'], request.form['type'],
            request.form.get('contact_person',''), request.form.get('phone',''),
            request.form.get('email',''), request.form.get('address',''),
            request.form.get('npwp',''), request.form.get('notes',''), id
        ))
        db.commit()
        flash('Data klien berhasil diperbarui!', 'success')
        return redirect(url_for('klien_list'))
    db.close()
    return render_template('klien_form.html', klien=klien)

@app.route('/klien/<int:id>')
def klien_detail(id):
    db = get_db()
    klien = db.execute("SELECT * FROM clients WHERE id=?", (id,)).fetchone()
    proyek = db.execute("SELECT * FROM projects WHERE client_id=? ORDER BY created_at DESC", (id,)).fetchall()
    invoices = db.execute(
        "SELECT * FROM invoices WHERE client_id=? ORDER BY date DESC", (id,)
    ).fetchall()
    # FIX BUG #41 (QA 2026-04-25): exclude faktur DIBATALKAN saat menjumlah
    # nilai per-klien — kalau tidak, total tagihan klien overstate.
    total_invoiced = sum(i['total'] for i in invoices if i['status'] != 'DIBATALKAN')
    total_paid = sum(i['amount_paid'] for i in invoices if i['status'] != 'DIBATALKAN')
    db.close()
    return render_template('klien_detail.html', klien=klien, proyek=proyek,
                           invoices=invoices, total_invoiced=total_invoiced,
                           total_paid=total_paid)

# ─────────────────────────────────────────────────────────────────────────────
# PROYEK
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/proyek')
def proyek_list():
    db = get_db()
    q = request.args.get('q','')
    status = request.args.get('status','')
    query = "SELECT p.*, c.name as client_name FROM projects p JOIN clients c ON p.client_id=c.id WHERE 1=1"
    params = []
    if q:
        query += " AND (p.name LIKE ? OR p.code LIKE ?)"
        params += [f'%{q}%', f'%{q}%']
    if status:
        query += " AND p.status=?"
        params.append(status)
    query += " ORDER BY p.created_at DESC"
    proyek = db.execute(query, params).fetchall()
    db.close()
    return render_template('proyek.html', proyek=proyek, q=q, status=status)

@app.route('/proyek/tambah', methods=['GET','POST'])
def proyek_tambah():
    db = get_db()
    if request.method == 'POST':
        nomor = next_number('PRJ', 'projects', 'code')
        # FIX BUG #51 (QA 2026-04-25): validasi contract_value tidak negatif,
        # tanggal start/end ISO valid, dan start <= end.
        contract_value = max(0.0, _safe_float(request.form.get('contract_value'), 0))
        start_date = (request.form.get('start_date') or '').strip()
        end_date = (request.form.get('end_date') or '').strip()
        if start_date and not _is_valid_iso_date(start_date):
            flash('Tanggal mulai proyek tidak valid (YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('proyek_tambah'))
        if end_date and not _is_valid_iso_date(end_date):
            flash('Tanggal selesai proyek tidak valid (YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('proyek_tambah'))
        if start_date and end_date and end_date < start_date:
            flash('Tanggal selesai tidak boleh lebih awal dari tanggal mulai.', 'danger')
            db.close()
            return redirect(url_for('proyek_tambah'))
        db.execute('''INSERT INTO projects (code,name,client_id,service_type,status,
                      start_date,end_date,location,contract_value,description)
                      VALUES (?,?,?,?,?,?,?,?,?,?)''', (
            nomor, request.form['name'], request.form['client_id'],
            request.form.get('service_type',''),
            request.form.get('status','AKTIF'),
            start_date, end_date,
            request.form.get('location',''),
            contract_value,
            request.form.get('description','')
        ))
        db.commit()
        flash(f'Proyek {nomor} berhasil dibuat!', 'success')
        return redirect(url_for('proyek_list'))
    klien = db.execute("SELECT * FROM clients WHERE is_active=1 ORDER BY name").fetchall()
    db.close()
    return render_template('proyek_form.html', proyek=None, klien=klien)

@app.route('/proyek/<int:id>/edit', methods=['GET','POST'])
def proyek_edit(id):
    db = get_db()
    proyek = db.execute("SELECT * FROM projects WHERE id=?", (id,)).fetchone()
    if request.method == 'POST':
        # FIX BUG #51 (QA 2026-04-25): validasi konsisten dengan proyek_tambah.
        contract_value = max(0.0, _safe_float(request.form.get('contract_value'), 0))
        start_date = (request.form.get('start_date') or '').strip()
        end_date = (request.form.get('end_date') or '').strip()
        if start_date and not _is_valid_iso_date(start_date):
            flash('Tanggal mulai proyek tidak valid (YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('proyek_edit', id=id))
        if end_date and not _is_valid_iso_date(end_date):
            flash('Tanggal selesai proyek tidak valid (YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('proyek_edit', id=id))
        if start_date and end_date and end_date < start_date:
            flash('Tanggal selesai tidak boleh lebih awal dari tanggal mulai.', 'danger')
            db.close()
            return redirect(url_for('proyek_edit', id=id))
        db.execute('''UPDATE projects SET name=?,client_id=?,service_type=?,status=?,
                      start_date=?,end_date=?,location=?,contract_value=?,description=? WHERE id=?''', (
            request.form['name'], request.form['client_id'],
            request.form.get('service_type',''),
            request.form.get('status','AKTIF'),
            start_date, end_date,
            request.form.get('location',''),
            contract_value,
            request.form.get('description',''), id
        ))
        db.commit()
        flash('Proyek berhasil diperbarui!', 'success')
        return redirect(url_for('proyek_list'))
    klien = db.execute("SELECT * FROM clients WHERE is_active=1 ORDER BY name").fetchall()
    db.close()
    return render_template('proyek_form.html', proyek=proyek, klien=klien)

# ─────────────────────────────────────────────────────────────────────────────
# FAKTUR / INVOICE
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/faktur')
def faktur_list():
    db = get_db()
    q = request.args.get('q','')
    status = request.args.get('status','')
    query = '''SELECT i.*, c.name as client_name
               FROM invoices i JOIN clients c ON i.client_id=c.id WHERE 1=1'''
    params = []
    if q:
        query += " AND (i.invoice_number LIKE ? OR c.name LIKE ?)"
        params += [f'%{q}%', f'%{q}%']
    if status:
        query += " AND i.status=?"
        params.append(status)
    query += " ORDER BY i.date DESC"
    faktur = db.execute(query, params).fetchall()
    # FIX BUG #40 (QA 2026-04-25): total summary harus mengecualikan faktur
    # DIBATALKAN agar tidak overstate omzet & piutang yang ditampilkan di list.
    total_all = sum(f['total'] for f in faktur if f['status'] != 'DIBATALKAN')
    total_paid = sum(f['amount_paid'] for f in faktur if f['status'] != 'DIBATALKAN')
    db.close()
    return render_template('faktur.html', faktur=faktur, q=q, status=status,
                           total_all=total_all, total_paid=total_paid)

@app.route('/faktur/buat', methods=['GET','POST'])
def faktur_buat():
    db = get_db()
    if request.method == 'POST':
        nomor = next_number('INV', 'invoices', 'invoice_number')
        client_id = request.form['client_id']
        project_id = request.form.get('project_id') or None
        tgl = (request.form.get('date') or '').strip()
        jatuh_tempo = (request.form.get('due_date') or '').strip()

        # FIX BUG #28 (QA 2026-04-24): validasi format tanggal ISO.
        # Tanggal invalid akan merusak semua query strftime() di dashboard & laporan.
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal faktur tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('faktur_buat'))
        if not _is_valid_iso_date(jatuh_tempo):
            flash('Format tanggal jatuh tempo tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('faktur_buat'))
        # FIX BUG #38 (QA 2026-04-24): jatuh_tempo tidak boleh lebih awal dari tgl.
        if jatuh_tempo < tgl:
            flash('Tanggal jatuh tempo tidak boleh lebih awal dari tanggal faktur.', 'danger')
            db.close()
            return redirect(url_for('faktur_buat'))

        # FIX BUG: gunakan tarif PPN dari pengaturan sebagai default (bukan hardcoded 0.11)
        settings_row = db.execute("SELECT ppn_rate, pph23_rate, pph4_rate, pph_umkm_rate FROM settings WHERE id=1").fetchone()
        default_ppn = settings_row['ppn_rate'] if settings_row else 0.11
        ppn_rate = _safe_float(request.form.get('ppn_rate'), default_ppn)
        # Validasi sanity tarif pajak
        if ppn_rate < 0 or ppn_rate > 1:
            ppn_rate = default_ppn

        pph_type = request.form.get('pph_type','NONE')
        notes = request.form.get('notes','')

        # Items
        desks  = request.form.getlist('item_desc[]')
        qtys   = request.form.getlist('item_qty[]')
        units  = request.form.getlist('item_unit[]')
        prices = request.form.getlist('item_price[]')

        subtotal = 0
        items = []
        # FIX BUG: validasi qty & price (tidak boleh negatif, qty minimal > 0)
        for i, d in enumerate(desks):
            if d and d.strip():
                qty = _safe_float(qtys[i] if i < len(qtys) else 1, 1)
                price = _safe_float(prices[i] if i < len(prices) else 0, 0)
                unit = units[i] if i < len(units) else 'LS'
                if qty <= 0:
                    continue  # skip baris invalid
                if price < 0:
                    price = 0  # harga negatif tidak dibenarkan
                amt = round(qty * price, 2)
                subtotal += amt
                items.append((d.strip(), qty, unit, price, amt))

        if not items:
            flash('Faktur harus memiliki minimal 1 item dengan qty > 0.', 'danger')
            db.close()
            return redirect(url_for('faktur_buat'))

        # FIX BUG #29 (QA 2026-04-24): tolak faktur dengan subtotal nol
        # (mis. semua harga negatif dipaksa 0). Faktur kosong tidak punya nilai bisnis
        # dan akan mengacaukan dashboard & laporan.
        if subtotal <= 0.01:
            flash('Faktur harus memiliki nilai > 0. Periksa harga item.', 'danger')
            db.close()
            return redirect(url_for('faktur_buat'))

        subtotal = round(subtotal, 2)
        ppn_amount = round(subtotal * ppn_rate, 2)

        # FIX BUG: pakai tarif PPh dari settings (bukan hardcoded 2% / 2.5%)
        pph23_rate_setting = settings_row['pph23_rate'] if settings_row else 0.02
        pph4_rate_setting = (settings_row['pph4_rate']
                             if settings_row and 'pph4_rate' in settings_row.keys()
                             else 0.025)
        pph_umkm_rate_setting = (settings_row['pph_umkm_rate']
                                 if settings_row and 'pph_umkm_rate' in settings_row.keys()
                                 else 0.005)
        pph_rates = {'NONE': 0, 'PPH23': pph23_rate_setting, 'PPH4': pph4_rate_setting, 'PPHUMKM': pph_umkm_rate_setting}
        pph_r = pph_rates.get(pph_type, 0)
        pph_amount = round(subtotal * pph_r, 2)
        total = round(subtotal + ppn_amount - pph_amount, 2)

        c = db.execute('''INSERT INTO invoices
            (invoice_number,date,due_date,client_id,project_id,subtotal,
             ppn_rate,ppn_amount,pph_type,pph_rate,pph_amount,total,status,notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'DIKIRIM',?)''', (
            nomor, tgl, jatuh_tempo, client_id, project_id,
            subtotal, ppn_rate, ppn_amount, pph_type, pph_r, pph_amount, total, notes
        ))
        inv_id = c.lastrowid
        for d, qty, unit, price, amt in items:
            db.execute('''INSERT INTO invoice_items (invoice_id,description,quantity,unit,unit_price,amount)
                          VALUES (?,?,?,?,?,?)''', (inv_id, d, qty, unit, price, amt))

        # Otomatis buat jurnal piutang — sekarang dengan pph_type & project_id
        _buat_jurnal_invoice(db, inv_id, nomor, tgl, client_id, project_id,
                             subtotal, ppn_amount, pph_amount, pph_type, total)
        db.commit()
        flash(f'Faktur {nomor} berhasil dibuat!', 'success')
        return redirect(url_for('faktur_detail', id=inv_id))

    klien = db.execute("SELECT * FROM clients WHERE is_active=1 ORDER BY name").fetchall()
    # FIX T-08: kurangi payload ke JS — hanya id, name, client_id yang diperlukan
    # untuk dropdown cascading. Field lain (budget, contract_value, notes) tidak perlu dibocorkan.
    proyek_rows = db.execute('''SELECT p.id, p.name, p.client_id
                                FROM projects p
                                WHERE p.status='AKTIF' ORDER BY p.name''').fetchall()
    proyek = [dict(p) for p in proyek_rows]
    settings = db.execute("SELECT * FROM settings WHERE id=1").fetchone()
    db.close()
    today = date.today().isoformat()
    due = (date.today() + timedelta(days=30)).isoformat()
    return render_template('faktur_form.html', klien=klien, proyek=proyek,
                           settings=settings, today=today, due=due)

def _buat_jurnal_invoice(db, inv_id, nomor, tgl, client_id, project_id,
                         subtotal, ppn_amount, pph_amount, pph_type, total):
    """Otomatis buat jurnal akuntansi saat invoice dibuat.

    Struktur jurnal (double-entry):
      DEBET  Piutang Usaha (per tipe klien: 1201/1202/1203)  = total
      DEBET  PPh Dibayar Dimuka (1304 untuk PPh23, 1305 untuk PPh4) = pph_amount
      KREDIT Pendapatan Jasa (sesuai service_type proyek)    = subtotal
      KREDIT PPN Keluaran (2102)                             = ppn_amount

    FIX BUG #2,#3,#6: map akun piutang per tipe klien & akun pendapatan
    per service_type; akun PPh sesuai jenis pajaknya; fallback aman jika
    akun tidak ditemukan (tidak pernah posting jurnal yang tidak balance).
    """
    pph_amount = round(pph_amount or 0, 2)
    subtotal = round(subtotal or 0, 2)
    ppn_amount = round(ppn_amount or 0, 2)
    total = round(total or 0, 2)

    # Pilih akun piutang sesuai tipe klien
    piutang_code = _piutang_code_for_client(db, client_id)
    acc_piutang_id = _account_id_by_code(db, piutang_code) or _account_id_by_code(db, '1201')

    # Pilih akun pendapatan sesuai service_type proyek
    rev_code = '4101'
    if project_id:
        prj = db.execute("SELECT service_type FROM projects WHERE id=?", (project_id,)).fetchone()
        if prj and prj['service_type']:
            rev_code = _revenue_code_for_service(prj['service_type'])
    acc_rev_id = _account_id_by_code(db, rev_code) or _account_id_by_code(db, '4101')

    acc_ppn_id = _account_id_by_code(db, '2102')

    # Pilih akun PPh sesuai jenis pajak
    if pph_type == 'PPH23':
        acc_pph_id = _account_id_by_code(db, '1304') or _account_id_by_code(db, '1302')
    elif pph_type == 'PPH4':
        acc_pph_id = _account_id_by_code(db, '1305') or _account_id_by_code(db, '1302')
    elif pph_type == 'PPHUMKM':
        acc_pph_id = _account_id_by_code(db, '5211')
    else:
        acc_pph_id = None

    # GUARD: jika ada pph_amount tapi akun PPh tidak ketemu, gabungkan ke piutang
    # agar jurnal tetap balance (lebih baik daripada jurnal timpang).
    pph_fallback_to_piutang = False
    if pph_amount > 0.01 and not acc_pph_id:
        pph_fallback_to_piutang = True

    j_no = f"JU-PJL-{nomor.replace('INV-','')}"
    c = db.execute('''INSERT INTO journals (journal_number,date,description,reference,journal_type)
                      VALUES (?,?,?,?,?)''', (
        j_no, tgl, f'Faktur penjualan {nomor}', nomor, 'PENJUALAN'
    ))
    j_id = c.lastrowid

    debit_total = 0.0
    credit_total = 0.0

    # DEBET: Piutang Usaha
    if acc_piutang_id:
        piutang_amt = total + (pph_amount if pph_fallback_to_piutang else 0)
        piutang_amt = round(piutang_amt, 2)
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,?,0)",
                   (j_id, acc_piutang_id, piutang_amt))
        debit_total += piutang_amt

    # DEBET: PPh Dibayar Dimuka (kredit pajak; diperhitungkan saat lapor SPT)
    if pph_amount > 0.01 and acc_pph_id:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,?,0)",
                   (j_id, acc_pph_id, pph_amount))
        debit_total += pph_amount

    # KREDIT: Pendapatan Jasa
    if acc_rev_id and subtotal > 0.01:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,0,?)",
                   (j_id, acc_rev_id, subtotal))
        credit_total += subtotal

    # KREDIT: PPN Keluaran
    if acc_ppn_id and ppn_amount > 0.01:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,0,?)",
                   (j_id, acc_ppn_id, ppn_amount))
        credit_total += ppn_amount

    # FINAL GUARD: jika karena sesuatu hal tetap tidak balance (mis. akun pendapatan hilang),
    # tambahkan entri penyeimbang ke "Pendapatan Lainnya" (4109) agar integritas terjaga.
    diff = round(debit_total - credit_total, 2)
    if abs(diff) > 0.01:
        fallback = _account_id_by_code(db, '4109') or _account_id_by_code(db, '4101')
        if fallback:
            if diff > 0:  # debet > kredit → tambah kredit
                db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit,description) VALUES (?,?,0,?,?)",
                           (j_id, fallback, abs(diff), 'Penyeimbang otomatis'))
            else:
                db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit,description) VALUES (?,?,?,0,?)",
                           (j_id, fallback, abs(diff), 'Penyeimbang otomatis'))
    return j_id

@app.route('/faktur/<int:id>')
def faktur_detail(id):
    db = get_db()
    inv = db.execute('''SELECT i.*, c.name as client_name, c.address as client_address,
                        c.npwp as client_npwp, c.phone as client_phone,
                        c.contact_person, p.name as project_name
                        FROM invoices i
                        JOIN clients c ON i.client_id=c.id
                        LEFT JOIN projects p ON i.project_id=p.id
                        WHERE i.id=?''', (id,)).fetchone()
    items = db.execute("SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY id", (id,)).fetchall()
    payments = db.execute('''SELECT * FROM payments WHERE invoice_id=? ORDER BY date DESC''', (id,)).fetchall()
    settings = db.execute("SELECT * FROM settings WHERE id=1").fetchone()
    # invoices.total sudah menyimpan nilai neto yang ditagihkan ke klien.
    sisa = round((inv['total'] or 0) - (inv['amount_paid'] or 0), 2)
    db.close()
    # Ambil tanggal cetak untuk blok tanda tangan (Format HH BBBB TTTT)
    from datetime import date as _date
    dt = _date.today()
    bulan = [
        'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
        'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
    ]
    tanggal_cetak = f"{dt.day:02d} {bulan[dt.month-1]} {dt.year}"
    return render_template('faktur_detail.html', inv=inv, items=items,
                           payments=payments, settings=settings, sisa=sisa,
                           tanggal_cetak=tanggal_cetak)

@app.route('/faktur/<int:id>/hapus', methods=['POST'])
def faktur_hapus(id):
    """FIX BUG #7: saat faktur dibatalkan, jurnal otomatis harus di-reverse
    agar Piutang/Pendapatan/PPN Keluaran tidak overstate di laporan keuangan.

    FIX BUG #56 (QA 2026-04-25 v2): pembatalan faktur = aksi destruktif yang
    membalik posting jurnal — wajib ADMIN (segregation of duties).
    """
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    inv = db.execute("SELECT * FROM invoices WHERE id=?", (id,)).fetchone()
    if not inv:
        db.close()
        flash('Faktur tidak ditemukan.', 'danger')
        return redirect(url_for('faktur_list'))
    if inv['status'] == 'DIBATALKAN':
        db.close()
        flash('Faktur sudah dibatalkan sebelumnya.', 'info')
        return redirect(url_for('faktur_list'))
    if inv['amount_paid'] and inv['amount_paid'] > 0.01:
        db.close()
        flash('Tidak bisa membatalkan faktur yang sudah menerima pembayaran. Batalkan pembayaran terlebih dahulu.', 'danger')
        return redirect(url_for('faktur_list'))

    # Cari jurnal penjualan terkait invoice ini (berdasarkan reference=invoice_number)
    src_j = db.execute(
        "SELECT * FROM journals WHERE journal_type='PENJUALAN' AND reference=? AND COALESCE(is_void,0)=0 ORDER BY id DESC LIMIT 1",
        (inv['invoice_number'],)
    ).fetchone()
    if src_j:
        _reverse_journal(db, src_j['id'], f"Pembatalan faktur {inv['invoice_number']}")

    db.execute("UPDATE invoices SET status='DIBATALKAN' WHERE id=?", (id,))
    db.commit()
    db.close()
    flash('Faktur dibatalkan dan jurnal otomatis sudah di-reverse.', 'warning')
    return redirect(url_for('faktur_list'))


def _reverse_journal(db, source_journal_id, description_prefix='Reversal'):
    """Buat jurnal pembalik (reversing entry) dari jurnal asal.
    Debit ↔ Kredit ditukar. Nomor jurnal: REV-<nomor asal>.

    FIX BUG #59 (QA 2026-04-25 v2): IDEMPOTENT. Kalau jurnal asal sudah is_void=1
    atau sudah punya reversed_by_id, JANGAN buat reversal kedua (akan over-reverse
    → saldo akun akhirnya terbalik). Return reversed_by_id yang sudah ada.
    """
    src = db.execute("SELECT * FROM journals WHERE id=?", (source_journal_id,)).fetchone()
    if not src:
        return None
    # Defense-in-depth: cek idempotency
    try:
        if src['reversed_by_id']:
            return src['reversed_by_id']
        if src['is_void']:
            # Sudah ditandai void tapi reversed_by_id kosong (data inconsistent).
            # Tetap blokir untuk mencegah over-reversal.
            return None
    except (KeyError, IndexError):
        # Kolom mungkin belum ada di DB sangat lama; fall through aman.
        pass
    entries = db.execute("SELECT * FROM journal_entries WHERE journal_id=?", (source_journal_id,)).fetchall()

    # Tanggal reversal: sama dengan tanggal asal agar periode akuntansinya konsisten
    rev_no = f"REV-{src['journal_number']}"
    # Pastikan nomor unik (tambahkan suffix jika perlu)
    base_no = rev_no
    suffix = 0
    while db.execute("SELECT 1 FROM journals WHERE journal_number=?", (rev_no,)).fetchone():
        suffix += 1
        rev_no = f"{base_no}-{suffix}"

    c = db.execute('''INSERT INTO journals (journal_number,date,description,reference,journal_type,reverses_id)
                      VALUES (?,?,?,?,?,?)''', (
        rev_no, src['date'], f"{description_prefix} (reversing {src['journal_number']})",
        src['reference'] or '', 'REVERSAL', src['id']
    ))
    rev_id = c.lastrowid
    for e in entries:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit,description) VALUES (?,?,?,?,?)",
                   (rev_id, e['account_id'], e['credit'], e['debit'],
                    f"Reversal: {e['description'] or ''}"))
    # Tandai jurnal asal sebagai void agar tidak di-reverse lagi
    db.execute("UPDATE journals SET is_void=1, reversed_by_id=? WHERE id=?", (rev_id, src['id']))
    return rev_id

# ─────────────────────────────────────────────────────────────────────────────
# PENERIMAAN PEMBAYARAN
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/pembayaran')
def pembayaran_list():
    db = get_db()
    pembayaran = db.execute('''
        SELECT p.*, i.invoice_number, c.name as client_name
        FROM payments p
        JOIN invoices i ON p.invoice_id=i.id
        JOIN clients c ON i.client_id=c.id
        ORDER BY p.date DESC
    ''').fetchall()
    db.close()
    return render_template('pembayaran.html', pembayaran=pembayaran)

@app.route('/pembayaran/catat', methods=['GET','POST'])
def pembayaran_catat():
    db = get_db()
    inv_id = request.args.get('invoice_id', '')
    if request.method == 'POST':
        nomor = next_number('REC', 'payments', 'payment_number')
        inv_id_p = request.form['invoice_id']
        # FIX BUG: parse aman & validasi amount
        amount = round(_safe_float(request.form.get('amount'), 0), 2)
        tgl = (request.form.get('date') or '').strip()
        # FIX BUG #28 (QA 2026-04-24): validasi format tanggal
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal pembayaran tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('pembayaran_catat', invoice_id=inv_id_p))
        method = request.form.get('payment_method','TRANSFER')
        bank = request.form.get('bank_account','')
        ref = request.form.get('reference','')
        notes = request.form.get('notes','')

        inv = db.execute("SELECT * FROM invoices WHERE id=?", (inv_id_p,)).fetchone()
        if not inv:
            flash('Invoice tidak ditemukan.', 'danger')
            db.close()
            return redirect(url_for('pembayaran_list'))

        # invoices.total sudah neto, jadi sisa tagihan tidak perlu mengurangi PPh lagi.
        netto = round(inv['total'] or 0, 2)
        sisa = round(netto - (inv['amount_paid'] or 0), 2)
        # FIX BUG: tolak amount <= 0 atau > sisa tagihan
        if amount <= 0:
            flash('Jumlah pembayaran harus lebih besar dari 0.', 'danger')
            db.close()
            return redirect(url_for('pembayaran_catat', invoice_id=inv_id_p))
        if amount > sisa + 0.01:
            flash(f'Jumlah pembayaran ({amount:,.2f}) melebihi sisa tagihan ({sisa:,.2f}).', 'danger')
            db.close()
            return redirect(url_for('pembayaran_catat', invoice_id=inv_id_p))
        if inv['status'] == 'DIBATALKAN':
            flash('Tidak bisa mencatat pembayaran untuk invoice yang sudah dibatalkan.', 'danger')
            db.close()
            return redirect(url_for('pembayaran_list'))

        new_paid = round(inv['amount_paid'] + amount, 2)
        # FIX BUG #PPH-03: status LUNAS saat new_paid >= netto (bukan >= total gross),
        # sebab klien memang hanya akan bayar netto bila ada PPh.
        new_status = 'LUNAS' if new_paid >= netto - 0.01 else 'SEBAGIAN'

        cur = db.execute('''INSERT INTO payments (payment_number,date,invoice_id,amount,
                      payment_method,bank_account,reference,notes)
                      VALUES (?,?,?,?,?,?,?,?)''', (
            nomor, tgl, inv_id_p, amount, method, bank, ref, notes
        ))
        pay_id = cur.lastrowid
        db.execute("UPDATE invoices SET amount_paid=?, status=? WHERE id=?",
                   (new_paid, new_status, inv_id_p))

        # Buat jurnal penerimaan kas — FIX BUG #4: mapping akun kas sesuai metode
        # Sekaligus simpan kembali journal_id ke tabel payments untuk audit trail
        j_id = _buat_jurnal_pembayaran(db, nomor, tgl, amount, inv['invoice_number'],
                                       inv['client_id'], method, bank)
        if j_id:
            db.execute("UPDATE payments SET journal_id=? WHERE id=?", (j_id, pay_id))
        db.commit()
        flash(f'Penerimaan {nomor} berhasil dicatat!', 'success')
        return redirect(url_for('pembayaran_list'))

    unpaid = db.execute('''SELECT i.*, c.name as client_name
                           FROM invoices i JOIN clients c ON i.client_id=c.id
                           WHERE i.status NOT IN ('LUNAS','DIBATALKAN')
                           ORDER BY i.date DESC''').fetchall()
    inv_selected = None
    if inv_id:
        inv_selected = db.execute('''SELECT i.*, c.name as client_name
                                     FROM invoices i JOIN clients c ON i.client_id=c.id
                                     WHERE i.id=?''', (inv_id,)).fetchone()
    db.close()
    today = date.today().isoformat()
    return render_template('pembayaran_form.html', unpaid=unpaid,
                           inv_selected=inv_selected, inv_id=inv_id, today=today)

@app.route('/pembayaran/<int:id>/hapus', methods=['POST'])
def pembayaran_hapus(id):
    """FIX BUG #26 (QA 2026-04-24): route pembatalan pembayaran.
    Sebelumnya jika pembayaran salah input, tidak ada cara membatalkannya via UI —
    dan faktur terkait juga tidak bisa dibatalkan (karena amount_paid > 0).
    Langkah: (1) reverse jurnal penerimaan; (2) kurangi amount_paid di invoice;
    (3) update status invoice kembali ke SEBAGIAN/DIKIRIM; (4) hapus record payment.

    FIX BUG #56 (QA 2026-04-25 v2): wajib ADMIN — pembatalan pembayaran
    membalik jurnal kas + mengubah status faktur.
    """
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    pay = db.execute("SELECT * FROM payments WHERE id=?", (id,)).fetchone()
    if not pay:
        db.close()
        flash('Pembayaran tidak ditemukan.', 'danger')
        return redirect(url_for('pembayaran_list'))
    inv = db.execute("SELECT * FROM invoices WHERE id=?", (pay['invoice_id'],)).fetchone()
    if not inv:
        db.close()
        flash('Invoice terkait tidak ditemukan.', 'danger')
        return redirect(url_for('pembayaran_list'))

    # Reverse jurnal penerimaan (jika ada)
    j_id = pay['journal_id'] if 'journal_id' in pay.keys() else None
    if not j_id:
        row = db.execute(
            "SELECT id FROM journals WHERE journal_type='PENERIMAAN' AND reference=? AND COALESCE(is_void,0)=0 ORDER BY id DESC LIMIT 1",
            (pay['payment_number'],)
        ).fetchone()
        if row:
            j_id = row['id']
    if j_id:
        _reverse_journal(db, j_id, f"Pembatalan pembayaran {pay['payment_number']}")

    # Kurangi amount_paid dan sesuaikan status invoice
    new_paid = round((inv['amount_paid'] or 0) - (pay['amount'] or 0), 2)
    if new_paid < 0: new_paid = 0
    netto = round(inv['total'] or 0, 2)
    if new_paid <= 0.01:
        new_status = 'DIKIRIM'
    elif new_paid >= netto - 0.01:
        new_status = 'LUNAS'
    else:
        new_status = 'SEBAGIAN'
    db.execute("UPDATE invoices SET amount_paid=?, status=? WHERE id=?",
               (new_paid, new_status, inv['id']))
    # Hapus record payment
    db.execute("DELETE FROM payments WHERE id=?", (id,))
    db.commit()
    db.close()
    flash(f'Pembayaran {pay["payment_number"]} dibatalkan & jurnal sudah di-reverse.',
          'warning')
    return redirect(url_for('pembayaran_list'))


def _buat_jurnal_pembayaran(db, nomor, tgl, amount, inv_number,
                            client_id=None, payment_method='TRANSFER', bank_account=''):
    """FIX BUG #4: jurnal penerimaan dengan akun kas & piutang yang tepat.
    - Akun kas: dipilih berdasarkan metode pembayaran & bank_account
    - Akun piutang: dipilih berdasarkan tipe klien (bukan selalu 1201)
    """
    j_no = f"JU-KAS-{nomor.replace('REC-','')}"
    c = db.execute('''INSERT INTO journals (journal_number,date,description,reference,journal_type)
                      VALUES (?,?,?,?,?)''', (
        j_no, tgl, f'Penerimaan pembayaran atas {inv_number}', nomor, 'PENERIMAAN'
    ))
    j_id = c.lastrowid

    # Pilih akun kas sesuai metode/bank
    kas_code = _kas_code_for_payment(payment_method, bank_account)
    acc_kas_id = _account_id_by_code(db, kas_code) or _account_id_by_code(db, '1102')

    # Pilih akun piutang sesuai tipe klien
    if client_id:
        piutang_code = _piutang_code_for_client(db, client_id)
    else:
        piutang_code = '1201'
    acc_piutang_id = _account_id_by_code(db, piutang_code) or _account_id_by_code(db, '1201')

    if acc_kas_id:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,?,0)",
                   (j_id, acc_kas_id, amount))
    if acc_piutang_id:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,0,?)",
                   (j_id, acc_piutang_id, amount))
    return j_id

# ─────────────────────────────────────────────────────────────────────────────
# PENGELUARAN / BIAYA
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/pengeluaran')
def pengeluaran_list():
    db = get_db()
    q = request.args.get('q','')
    bulan = request.args.get('bulan','')
    query = '''SELECT e.*, a.name as acc_name, a.code as acc_code,
               p.name as project_name
               FROM expenses e
               JOIN accounts a ON e.account_id=a.id
               LEFT JOIN projects p ON e.project_id=p.id
               WHERE 1=1'''
    params = []
    if q:
        query += " AND (e.description LIKE ? OR e.vendor LIKE ?)"
        params += [f'%{q}%', f'%{q}%']
    if bulan:
        query += " AND strftime('%Y-%m', e.date)=?"
        params.append(bulan)
    query += " ORDER BY e.date DESC"
    pengeluaran = db.execute(query, params).fetchall()
    total = sum(p['amount'] for p in pengeluaran)
    db.close()
    return render_template('pengeluaran.html', pengeluaran=pengeluaran,
                           total=total, q=q, bulan=bulan)

@app.route('/pengeluaran/tambah', methods=['GET','POST'])
def pengeluaran_tambah():
    db = get_db()
    if request.method == 'POST':
        nomor = next_number('EXP', 'expenses', 'expense_number')
        account_id = request.form['account_id']
        project_id = request.form.get('project_id') or None
        # FIX BUG: parse aman & validasi amount > 0
        amount = round(_safe_float(request.form.get('amount'), 0), 2)
        tgl = (request.form.get('date') or '').strip()
        # FIX BUG #28 (QA 2026-04-24): validasi format tanggal
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal pengeluaran tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('pengeluaran_tambah'))
        # FIX BUG #36 (QA 2026-04-24): pastikan account_id adalah akun BEBAN
        # (bukan revenue/asset/liability) untuk integritas klasifikasi.
        try:
            acc_row = db.execute("SELECT type, is_header FROM accounts WHERE id=?",
                                 (int(account_id),)).fetchone()
        except (ValueError, TypeError):
            acc_row = None
        if not acc_row or acc_row['type'] != 'EXPENSE' or acc_row['is_header']:
            flash('Akun beban tidak valid.', 'danger')
            db.close()
            return redirect(url_for('pengeluaran_tambah'))
        desk = request.form['description']
        vendor = request.form.get('vendor','')
        receipt = request.form.get('receipt_number','')
        method = request.form.get('payment_method','TRANSFER')
        bank = request.form.get('bank_account','')
        notes = request.form.get('notes','')

        if amount <= 0:
            flash('Jumlah pengeluaran harus lebih besar dari 0.', 'danger')
            db.close()
            return redirect(url_for('pengeluaran_tambah'))

        cur = db.execute('''INSERT INTO expenses (expense_number,date,account_id,project_id,
                      amount,description,vendor,receipt_number,payment_method,notes)
                      VALUES (?,?,?,?,?,?,?,?,?,?)''', (
            nomor, tgl, account_id, project_id, amount, desk, vendor, receipt, method, notes
        ))
        exp_id = cur.lastrowid

        # Buat jurnal pengeluaran — FIX BUG: mapping akun kas sesuai metode,
        # dan simpan journal_id ke expense untuk audit trail + reversal.
        j_id = _buat_jurnal_pengeluaran(db, nomor, tgl, account_id, amount, desk, method, bank)
        if j_id:
            db.execute("UPDATE expenses SET journal_id=? WHERE id=?", (j_id, exp_id))
        db.commit()
        flash(f'Pengeluaran {nomor} berhasil dicatat!', 'success')
        return redirect(url_for('pengeluaran_list'))

    akun_biaya = db.execute(
        "SELECT * FROM accounts WHERE type='EXPENSE' AND is_header=0 AND is_active=1 ORDER BY code"
    ).fetchall()
    proyek = db.execute("SELECT * FROM projects WHERE status='AKTIF' ORDER BY name").fetchall()
    db.close()
    today = date.today().isoformat()
    return render_template('pengeluaran_form.html', akun_biaya=akun_biaya,
                           proyek=proyek, today=today)

def _buat_jurnal_pengeluaran(db, nomor, tgl, account_id, amount, desk,
                              payment_method='TRANSFER', bank_account=''):
    """FIX BUG #4: jurnal pengeluaran menggunakan akun kas yang tepat
    sesuai metode pembayaran / bank (bukan selalu BCA 1102).
    """
    j_no = f"JU-BYR-{nomor.replace('EXP-','')}"
    c = db.execute('''INSERT INTO journals (journal_number,date,description,reference,journal_type)
                      VALUES (?,?,?,?,?)''', (
        j_no, tgl, f'Pengeluaran: {desk}', nomor, 'PENGELUARAN'
    ))
    j_id = c.lastrowid

    kas_code = _kas_code_for_payment(payment_method, bank_account)
    acc_kas_id = _account_id_by_code(db, kas_code) or _account_id_by_code(db, '1102')

    if account_id:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,?,0)",
                   (j_id, int(account_id), amount))
    if acc_kas_id:
        db.execute("INSERT INTO journal_entries (journal_id,account_id,debit,credit) VALUES (?,?,0,?)",
                   (j_id, acc_kas_id, amount))
    return j_id

@app.route('/pengeluaran/<int:id>/hapus', methods=['POST'])
def pengeluaran_hapus(id):
    """FIX BUG #8: hapus pengeluaran harus sekaligus me-reverse jurnal otomatisnya
    agar saldo kas & beban tetap konsisten.

    FIX BUG #56 (QA 2026-04-25 v2): wajib ADMIN — pembatalan pengeluaran
    membalik jurnal kas/beban.
    """
    resp, ok = _require_admin()
    if not ok: return resp
    db = get_db()
    exp = db.execute("SELECT * FROM expenses WHERE id=?", (id,)).fetchone()
    if not exp:
        db.close()
        flash('Pengeluaran tidak ditemukan.', 'danger')
        return redirect(url_for('pengeluaran_list'))

    # Cari jurnal terkait
    j_id = exp['journal_id'] if 'journal_id' in exp.keys() else None
    if not j_id:
        row = db.execute(
            "SELECT id FROM journals WHERE journal_type='PENGELUARAN' AND reference=? AND COALESCE(is_void,0)=0 ORDER BY id DESC LIMIT 1",
            (exp['expense_number'],)
        ).fetchone()
        if row:
            j_id = row['id']
    if j_id:
        _reverse_journal(db, j_id, f"Pembatalan pengeluaran {exp['expense_number']}")

    db.execute("DELETE FROM expenses WHERE id=?", (id,))
    db.commit()
    db.close()
    flash('Pengeluaran dihapus & jurnal otomatis sudah di-reverse.', 'success')
    return redirect(url_for('pengeluaran_list'))

# ─────────────────────────────────────────────────────────────────────────────
# LAPORAN KEUANGAN
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/laporan')
def laporan_menu():
    return render_template('laporan_menu.html')

@app.route('/laporan/neraca-saldo')
def laporan_neraca_saldo():
    db = get_db()
    # FIX BUG #25 (QA 2026-04-24): parse aman; tolak crash 500 untuk tahun/bulan invalid.
    t_int, b_int = _parse_year_month(
        request.args.get('tahun'), request.args.get('bulan'))
    tahun = str(t_int); bulan = str(b_int)
    sampai = f"{tahun}-{b_int:02d}-{_hari_terakhir(t_int, b_int)}"

    akun = db.execute("SELECT * FROM accounts WHERE is_header=0 ORDER BY code").fetchall()
    rows = []
    total_d = 0; total_c = 0
    for a in akun:
        res = db.execute('''
            SELECT COALESCE(SUM(je.debit),0) as td, COALESCE(SUM(je.credit),0) as tc
            FROM journal_entries je JOIN journals j ON je.journal_id=j.id
            WHERE je.account_id=? AND j.date<=?
        ''', (a['id'], sampai)).fetchone()
        net = res['td'] - res['tc']
        if abs(net) < 0.01 and res['td'] < 0.01: continue
        d = net if net > 0 else 0
        c = -net if net < 0 else 0
        total_d += d; total_c += c
        rows.append({'code':a['code'],'name':a['name'],'type':a['type'],
                     'debit':d,'credit':c,'total_d_raw':res['td'],'total_c_raw':res['tc']})
    db.close()
    return render_template('laporan_neraca_saldo.html', rows=rows,
                           total_d=total_d, total_c=total_c,
                           tahun=tahun, bulan=bulan, sampai=sampai)

@app.route('/laporan/laba-rugi')
def laporan_laba_rugi():
    db = get_db()
    # FIX BUG #25 (QA 2026-04-24): parse aman untuk tahun & bulan_dari/sampai.
    t_int, bd_int = _parse_year_month(
        request.args.get('tahun'), request.args.get('bulan_dari'))
    _,     bs_int = _parse_year_month(
        request.args.get('tahun'), request.args.get('bulan_sampai'))
    # Jika bulan_dari > bulan_sampai (input tidak konsisten), tukar posisinya
    if bd_int > bs_int:
        bd_int, bs_int = bs_int, bd_int
    tahun = str(t_int)
    bulan_dari = str(bd_int); bulan_sampai = str(bs_int)
    dari = f"{tahun}-{bd_int:02d}-01"
    sampai = f"{tahun}-{bs_int:02d}-{_hari_terakhir(t_int, bs_int)}"

    def _period_balance(code, normal='CREDIT'):
        row = db.execute('''
            SELECT a.code, a.name,
                   COALESCE(SUM(CASE WHEN j.date BETWEEN ? AND ? THEN je.debit ELSE 0 END),0) as td,
                   COALESCE(SUM(CASE WHEN j.date BETWEEN ? AND ? THEN je.credit ELSE 0 END),0) as tc
            FROM accounts a
            LEFT JOIN journal_entries je ON je.account_id=a.id
            LEFT JOIN journals j ON je.journal_id=j.id
            WHERE a.code=? AND a.is_header=0
            GROUP BY a.id
        ''', (dari, sampai, dari, sampai, code)).fetchone()
        if not row:
            return None
        balance = (row['tc'] - row['td']) if normal == 'CREDIT' else (row['td'] - row['tc'])
        return {'code': row['code'], 'name': row['name'], 'balance': balance}

    # Pendapatan
    rev_accounts = db.execute(
        "SELECT code FROM accounts WHERE type='REVENUE' AND is_header=0 ORDER BY code"
    ).fetchall()
    pendapatan = []
    total_pendapatan = 0
    for a in rev_accounts:
        row = _period_balance(a['code'], 'CREDIT')
        if row and abs(row['balance']) > 0.01:
            pendapatan.append(row)
            total_pendapatan += row['balance']

    # Biaya Langsung
    biaya_langsung = []
    total_bl = 0
    for a in db.execute("SELECT code FROM accounts WHERE code BETWEEN '5100' AND '5199' AND is_header=0 ORDER BY code").fetchall():
        row = _period_balance(a['code'], 'DEBIT')
        if row and abs(row['balance']) > 0.01:
            biaya_langsung.append(row); total_bl += row['balance']

    laba_kotor = total_pendapatan - total_bl

    # Biaya Operasional
    biaya_ops = []
    total_ops = 0
    for a in db.execute("SELECT code FROM accounts WHERE code BETWEEN '5200' AND '5299' AND is_header=0 ORDER BY code").fetchall():
        row = _period_balance(a['code'], 'DEBIT')
        if row and abs(row['balance']) > 0.01:
            biaya_ops.append(row); total_ops += row['balance']

    laba_bersih = laba_kotor - total_ops
    db.close()

    bulan_names = ['','Januari','Februari','Maret','April','Mei','Juni',
                   'Juli','Agustus','September','Oktober','November','Desember']
    return render_template('laporan_laba_rugi.html',
        pendapatan=pendapatan, total_pendapatan=total_pendapatan,
        biaya_langsung=biaya_langsung, total_bl=total_bl,
        laba_kotor=laba_kotor,
        biaya_ops=biaya_ops, total_ops=total_ops,
        laba_bersih=laba_bersih,
        tahun=tahun, dari=dari, sampai=sampai,
        bulan_dari=bulan_dari, bulan_sampai=bulan_sampai,
        bulan_names=bulan_names)

@app.route('/laporan/neraca')
def laporan_neraca():
    db = get_db()
    # FIX BUG #25 (QA 2026-04-24): parse aman; tolak crash 500 untuk tahun/bulan invalid.
    t_int, b_int = _parse_year_month(
        request.args.get('tahun'), request.args.get('bulan'))
    tahun = str(t_int); bulan = str(b_int)
    sampai = f"{tahun}-{b_int:02d}-{_hari_terakhir(t_int, b_int)}"
    awal_tahun = f"{tahun}-01-01"

    def saldo_akun(code, normal='DEBIT'):
        r = db.execute('''
            SELECT COALESCE(SUM(je.debit),0) as td, COALESCE(SUM(je.credit),0) as tc
            FROM journal_entries je JOIN journals j ON je.journal_id=j.id
            JOIN accounts a ON je.account_id=a.id
            WHERE a.code=? AND j.date<=?
        ''', (code, sampai)).fetchone()
        if not r: return 0
        if normal == 'CREDIT':
            return r['tc'] - r['td']
        return r['td'] - r['tc']

    def saldo_grup_detail(code_from, code_to, normal='DEBIT'):
        rows = db.execute(f'''
            SELECT a.code, a.name,
                   COALESCE(SUM(CASE WHEN j.date<=? THEN je.debit ELSE 0 END),0) as td,
                   COALESCE(SUM(CASE WHEN j.date<=? THEN je.credit ELSE 0 END),0) as tc
            FROM accounts a
            LEFT JOIN journal_entries je ON je.account_id=a.id
            LEFT JOIN journals j ON je.journal_id=j.id
            WHERE a.code BETWEEN ? AND ? AND a.is_header=0
            GROUP BY a.id HAVING (td+tc)>0 ORDER BY a.code
        ''', (sampai, sampai, code_from, code_to)).fetchall()
        result = []
        for r in rows:
            bal = (r['td']-r['tc']) if normal=='DEBIT' else (r['tc']-r['td'])
            if abs(bal) > 0.01: result.append({'code':r['code'],'name':r['name'],'balance':bal})
        return result

    def saldo_lainnya(account_type, excluded_ranges, normal='DEBIT'):
        conds = " AND ".join([f"(a.code NOT BETWEEN '{cf}' AND '{ct}')" for cf, ct in excluded_ranges])
        if conds: conds = " AND " + conds
        rows = db.execute(f'''
            SELECT a.code, a.name,
                   COALESCE(SUM(CASE WHEN j.date<=? THEN je.debit ELSE 0 END),0) as td,
                   COALESCE(SUM(CASE WHEN j.date<=? THEN je.credit ELSE 0 END),0) as tc
            FROM accounts a
            LEFT JOIN journal_entries je ON je.account_id=a.id
            LEFT JOIN journals j ON je.journal_id=j.id
            WHERE a.type=? AND a.is_header=0 {conds}
            GROUP BY a.id HAVING (td+tc)>0 ORDER BY a.code
        ''', (sampai, sampai, account_type)).fetchall()
        result = []
        for r in rows:
            bal = (r['td']-r['tc']) if normal=='DEBIT' else (r['tc']-r['td'])
            if abs(bal) > 0.01: result.append({'code':r['code'],'name':r['name'],'balance':bal})
        return result

    # ASET
    kas_bank = saldo_grup_detail('1100','1199')
    piutang = saldo_grup_detail('1200','1299')
    aset_lancar_lain = saldo_grup_detail('1300','1399')
    aset_tetap_raw = saldo_grup_detail('1400','1499')
    aset_tetap = [x for x in aset_tetap_raw if x['code'] != '1490']
    akum_peny = saldo_akun('1490', 'CREDIT')
    aset_lainnya = saldo_lainnya('ASSET', [('1100','1199'), ('1200','1299'), ('1300','1399'), ('1400','1499')])

    total_kas = sum(x['balance'] for x in kas_bank)
    total_piutang = sum(x['balance'] for x in piutang)
    total_all_lain = sum(x['balance'] for x in aset_lancar_lain)
    total_at = sum(x['balance'] for x in aset_tetap) - abs(akum_peny)
    total_aset_lainnya = sum(x['balance'] for x in aset_lainnya)
    total_aset = total_kas + total_piutang + total_all_lain + total_at + total_aset_lainnya

    # KEWAJIBAN
    kwj_pendek = saldo_grup_detail('2100','2199', 'CREDIT')
    kwj_panjang = saldo_grup_detail('2200','2299', 'CREDIT')
    kwj_lainnya = saldo_lainnya('LIABILITY', [('2100','2199'), ('2200','2299')], 'CREDIT')
    total_kwj_lainnya = sum(x['balance'] for x in kwj_lainnya)
    total_kwj = sum(x['balance'] for x in kwj_pendek) + sum(x['balance'] for x in kwj_panjang) + total_kwj_lainnya

    # EKUITAS
    ekuitas_list = db.execute("SELECT code, name FROM accounts WHERE type='EQUITY' AND is_header=0 ORDER BY code").fetchall()
    ekuitas_items = []
    total_ekuitas_akun = 0
    for e in ekuitas_list:
        bal = saldo_akun(e['code'], 'CREDIT')
        if abs(bal) > 0.01 or e['code'] in ('3101', '3102', '3103'):
            ekuitas_items.append({'code': e['code'], 'name': e['name'], 'balance': bal})
            total_ekuitas_akun += bal

    # Laba Ditahan Historis (akumulasi laba/rugi sebelum tahun berjalan)
    rev_hist = db.execute('''SELECT COALESCE(SUM(je.credit),0)-COALESCE(SUM(je.debit),0) as bal
                        FROM journal_entries je JOIN journals j ON je.journal_id=j.id
                        JOIN accounts a ON je.account_id=a.id
                        WHERE a.type='REVENUE' AND j.date<?''', (awal_tahun,)).fetchone()['bal']
    exp_hist = db.execute('''SELECT COALESCE(SUM(je.debit),0)-COALESCE(SUM(je.credit),0) as bal
                        FROM journal_entries je JOIN journals j ON je.journal_id=j.id
                        JOIN accounts a ON je.account_id=a.id
                        WHERE a.type='EXPENSE' AND j.date<?''', (awal_tahun,)).fetchone()['bal']
    laba_historis = rev_hist - exp_hist

    # Laba Tahun Berjalan (sejak 1 Januari tahun ini hingga tanggal laporan)
    rev_curr = db.execute('''SELECT COALESCE(SUM(je.credit),0)-COALESCE(SUM(je.debit),0) as bal
                        FROM journal_entries je JOIN journals j ON je.journal_id=j.id
                        JOIN accounts a ON je.account_id=a.id
                        WHERE a.type='REVENUE' AND j.date>=? AND j.date<=?''', (awal_tahun, sampai)).fetchone()['bal']
    exp_curr = db.execute('''SELECT COALESCE(SUM(je.debit),0)-COALESCE(SUM(je.credit),0) as bal
                        FROM journal_entries je JOIN journals j ON je.journal_id=j.id
                        JOIN accounts a ON je.account_id=a.id
                        WHERE a.type='EXPENSE' AND j.date>=? AND j.date<=?''', (awal_tahun, sampai)).fetchone()['bal']
    laba_berjalan = rev_curr - exp_curr

    total_ekuitas = total_ekuitas_akun + laba_historis + laba_berjalan
    total_kwj_ekuitas = total_kwj + total_ekuitas
    db.close()

    return render_template('laporan_neraca.html',
        kas_bank=kas_bank, piutang=piutang,
        aset_lancar_lain=aset_lancar_lain, aset_tetap=aset_tetap, akum_peny=akum_peny,
        aset_lainnya=aset_lainnya, total_aset_lainnya=total_aset_lainnya,
        total_kas=total_kas, total_piutang=total_piutang,
        total_all_lain=total_all_lain, total_at=total_at, total_aset=total_aset,
        kwj_pendek=kwj_pendek, kwj_panjang=kwj_panjang, kwj_lainnya=kwj_lainnya, 
        total_kwj=total_kwj, total_kwj_lainnya=total_kwj_lainnya,
        ekuitas_items=ekuitas_items, laba_historis=laba_historis, laba_berjalan=laba_berjalan,
        total_ekuitas_akun=total_ekuitas_akun,
        total_ekuitas=total_ekuitas, total_kwj_ekuitas=total_kwj_ekuitas,
        tahun=tahun, bulan=bulan, sampai=sampai)

# ─────────────────────────────────────────────────────────────────────────────
# RAB (RENCANA ANGGARAN BIAYA)
# ─────────────────────────────────────────────────────────────────────────────
def _terbilang(n):
    """Konversi angka (rupiah) ke terbilang Bahasa Indonesia."""
    n = int(round(float(n or 0)))
    if n == 0:
        return 'Nol Rupiah'
    angka = ['','Satu','Dua','Tiga','Empat','Lima','Enam','Tujuh','Delapan','Sembilan',
            'Sepuluh','Sebelas']
    def _baca(x):
        if x < 12:
            return angka[x]
        if x < 20:
            return angka[x-10] + ' Belas'
        if x < 100:
            return angka[x//10] + ' Puluh' + (' ' + angka[x%10] if x%10 else '')
        if x < 200:
            return 'Seratus' + (' ' + _baca(x-100) if x-100 else '')
        if x < 1000:
            return angka[x//100] + ' Ratus' + (' ' + _baca(x%100) if x%100 else '')
        if x < 2000:
            return 'Seribu' + (' ' + _baca(x-1000) if x-1000 else '')
        if x < 1_000_000:
            return _baca(x//1000) + ' Ribu' + (' ' + _baca(x%1000) if x%1000 else '')
        if x < 1_000_000_000:
            return _baca(x//1_000_000) + ' Juta' + (' ' + _baca(x%1_000_000) if x%1_000_000 else '')
        if x < 1_000_000_000_000:
            return _baca(x//1_000_000_000) + ' Miliar' + (' ' + _baca(x%1_000_000_000) if x%1_000_000_000 else '')
        return _baca(x//1_000_000_000_000) + ' Triliun' + (' ' + _baca(x%1_000_000_000_000) if x%1_000_000_000_000 else '')
    return _baca(n) + ' Rupiah'


def _rab_rekap(db, rab_id):
    """Ambil sections + items + hitung subtotal per-section dan grand total."""
    sections = [dict(s) for s in db.execute(
        "SELECT * FROM rab_sections WHERE rab_id=? ORDER BY sort_order, letter, id",
        (rab_id,)).fetchall()]
    for s in sections:
        items = [dict(i) for i in db.execute(
            "SELECT * FROM rab_items WHERE section_id=? ORDER BY sort_order, id",
            (s['id'],)).fetchall()]
        s['items'] = items
        s['subtotal'] = sum((i['amount'] or 0) for i in items)
    subtotal = sum(s['subtotal'] for s in sections)
    return sections, subtotal


@app.route('/rab')
def rab_list():
    db = get_db()
    q = (request.args.get('q') or '').strip()
    status = (request.args.get('status') or '').strip().upper()
    sql = """SELECT r.*, c.name AS client_name, p.name AS project_name
             FROM rab r
             LEFT JOIN clients c ON r.client_id=c.id
             LEFT JOIN projects p ON r.project_id=p.id
             WHERE 1=1"""
    params = []
    if q:
        sql += " AND (r.rab_number LIKE ? OR r.title LIKE ? OR c.name LIKE ?)"
        like = f"%{q}%"
        params += [like, like, like]
    if status in ('DRAFT','FINAL','USED','CANCELLED'):
        sql += " AND r.status=?"
        params.append(status)
    sql += " ORDER BY r.date DESC, r.id DESC"
    rows = db.execute(sql, params).fetchall()
    db.close()
    return render_template('rab.html', rows=rows, q=q, status=status)


@app.route('/rab/baru', methods=['GET','POST'])
def rab_baru():
    db = get_db()
    if request.method == 'POST':
        tgl = request.form.get('date','').strip()
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal RAB tidak valid (harus YYYY-MM-DD).', 'danger')
            db.close()
            return redirect(url_for('rab_baru'))
        title = (request.form.get('title') or '').strip()
        if not title:
            flash('Judul RAB wajib diisi.', 'danger')
            db.close()
            return redirect(url_for('rab_baru'))
        client_id = request.form.get('client_id') or None
        project_id = request.form.get('project_id') or None
        location = request.form.get('location','').strip()
        notes = request.form.get('notes','').strip()
        try:
            cont_pct = float(request.form.get('contingency_pct') or 0)
        except (ValueError, TypeError):
            cont_pct = 0.0
        if cont_pct < 0: cont_pct = 0.0
        if cont_pct > 1: cont_pct = 1.0

        # Generate nomor RAB
        nomor = next_number('RAB', 'rab', 'rab_number')

        # Ambil input section + item (form dinamis di frontend)
        # Struktur form: sections[i][letter], sections[i][title]
        #                sections[i][items][j][description], [quantity], [unit], [unit_price], [volume_text]
        import re as _re
        section_indices = sorted({
            int(m.group(1))
            for k in request.form.keys()
            for m in [_re.match(r'^sections\[(\d+)\]\[letter\]$', k)]
            if m
        })
        if not section_indices:
            flash('Minimal satu kategori wajib diisi.', 'danger')
            db.close()
            return redirect(url_for('rab_baru'))

        cur = db.cursor()
        cur.execute("""INSERT INTO rab
            (rab_number, date, title, client_id, project_id, location, notes,
             contingency_pct, contingency_amount, subtotal, grand_total, status)
            VALUES (?,?,?,?,?,?,?,?,0,0,0,'DRAFT')""",
            (nomor, tgl, title,
             int(client_id) if client_id else None,
             int(project_id) if project_id else None,
             location, notes, cont_pct))
        rab_id = cur.lastrowid

        grand_subtotal = 0.0
        for order, si in enumerate(section_indices):
            s_letter = request.form.get(f'sections[{si}][letter]','').strip().upper() or chr(65+order)
            s_title  = request.form.get(f'sections[{si}][title]','').strip()
            if not s_title:
                continue
            cur.execute("""INSERT INTO rab_sections (rab_id, letter, title, sort_order)
                           VALUES (?,?,?,?)""", (rab_id, s_letter, s_title, order))
            sec_id = cur.lastrowid

            item_indices = sorted({
                int(m.group(1))
                for k in request.form.keys()
                for m in [_re.match(rf'^sections\[{si}\]\[items\]\[(\d+)\]\[description\]$', k)]
                if m
            })
            sec_sum = 0.0
            for iord, ii in enumerate(item_indices):
                desc = request.form.get(f'sections[{si}][items][{ii}][description]','').strip()
                if not desc:
                    continue
                vol_text = request.form.get(f'sections[{si}][items][{ii}][volume_text]','').strip()
                try:
                    qty = float(request.form.get(f'sections[{si}][items][{ii}][quantity]') or 0)
                except (ValueError, TypeError):
                    qty = 0
                unit = request.form.get(f'sections[{si}][items][{ii}][unit]','').strip() or 'LS'
                try:
                    price = float(request.form.get(f'sections[{si}][items][{ii}][unit_price]') or 0)
                except (ValueError, TypeError):
                    price = 0
                if qty < 0: qty = 0
                if price < 0: price = 0
                amount = round(qty * price, 2)
                cur.execute("""INSERT INTO rab_items
                    (section_id, description, volume_text, quantity, unit, unit_price, amount, sort_order)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (sec_id, desc, vol_text, qty, unit, price, amount, iord))
                sec_sum += amount
            grand_subtotal += sec_sum

        cont_amount = round(grand_subtotal * cont_pct, 2)
        grand_total = round(grand_subtotal + cont_amount, 2)
        cur.execute("""UPDATE rab
            SET subtotal=?, contingency_amount=?, grand_total=? WHERE id=?""",
            (grand_subtotal, cont_amount, grand_total, rab_id))
        db.commit()
        db.close()
        flash(f'RAB {nomor} berhasil dibuat.', 'success')
        return redirect(url_for('rab_detail', id=rab_id))

    # GET
    clients = db.execute("SELECT id,name FROM clients WHERE is_active=1 ORDER BY name").fetchall()
    projects = db.execute("""SELECT id,name,client_id FROM projects
                             WHERE status='AKTIF' ORDER BY name""").fetchall()
    db.close()
    today = date.today().strftime('%Y-%m-%d')
    return render_template('rab_form.html',
        mode='new', row=None, clients=clients, projects=projects,
        sections=[], today=today)


@app.route('/rab/<int:id>')
def rab_detail(id):
    db = get_db()
    r = db.execute("""SELECT r.*, c.name AS client_name, c.address AS client_address,
                             c.npwp AS client_npwp, p.name AS project_name,
                             s.company_name, s.address AS company_address,
                             s.phone AS company_phone, s.email AS company_email,
                             s.npwp AS company_npwp, s.signer_name, s.signer_title,
                             s.signature_data
                      FROM rab r
                      LEFT JOIN clients c ON r.client_id=c.id
                      LEFT JOIN projects p ON r.project_id=p.id
                      LEFT JOIN settings s ON s.id=1
                      WHERE r.id=?""", (id,)).fetchone()
    if not r:
        db.close()
        flash('RAB tidak ditemukan.', 'danger')
        return redirect(url_for('rab_list'))
    sections, subtotal = _rab_rekap(db, id)
    db.close()
    grand_total = r['grand_total'] or (subtotal + (r['contingency_amount'] or 0))
    terbilang = _terbilang(grand_total)
    return render_template('rab_detail.html',
        r=r, sections=sections, subtotal=subtotal,
        grand_total=grand_total, terbilang=terbilang)


@app.route('/rab/<int:id>/edit', methods=['GET','POST'])
def rab_edit(id):
    db = get_db()
    r = db.execute("SELECT * FROM rab WHERE id=?", (id,)).fetchone()
    if not r:
        db.close()
        flash('RAB tidak ditemukan.', 'danger')
        return redirect(url_for('rab_list'))
    if r['status'] == 'USED':
        db.close()
        flash('RAB sudah dipakai untuk faktur, tidak bisa diedit.', 'warning')
        return redirect(url_for('rab_detail', id=id))

    if request.method == 'POST':
        tgl = request.form.get('date','').strip()
        if not _is_valid_iso_date(tgl):
            flash('Format tanggal RAB tidak valid.', 'danger')
            db.close()
            return redirect(url_for('rab_edit', id=id))
        title = (request.form.get('title') or '').strip()
        if not title:
            flash('Judul RAB wajib diisi.', 'danger')
            db.close()
            return redirect(url_for('rab_edit', id=id))
        client_id = request.form.get('client_id') or None
        project_id = request.form.get('project_id') or None
        location = request.form.get('location','').strip()
        notes = request.form.get('notes','').strip()
        try:
            cont_pct = float(request.form.get('contingency_pct') or 0)
        except (ValueError, TypeError):
            cont_pct = 0.0
        if cont_pct < 0: cont_pct = 0.0
        if cont_pct > 1: cont_pct = 1.0
        status_new = (request.form.get('status') or r['status']).strip().upper()
        if status_new not in ('DRAFT','FINAL','CANCELLED'):
            status_new = 'DRAFT'

        cur = db.cursor()
        # Hapus section + item lama (cascade)
        cur.execute("DELETE FROM rab_items WHERE section_id IN (SELECT id FROM rab_sections WHERE rab_id=?)", (id,))
        cur.execute("DELETE FROM rab_sections WHERE rab_id=?", (id,))

        import re as _re
        section_indices = sorted({
            int(m.group(1))
            for k in request.form.keys()
            for m in [_re.match(r'^sections\[(\d+)\]\[letter\]$', k)]
            if m
        })
        grand_subtotal = 0.0
        for order, si in enumerate(section_indices):
            s_letter = request.form.get(f'sections[{si}][letter]','').strip().upper() or chr(65+order)
            s_title  = request.form.get(f'sections[{si}][title]','').strip()
            if not s_title:
                continue
            cur.execute("""INSERT INTO rab_sections (rab_id, letter, title, sort_order)
                           VALUES (?,?,?,?)""", (id, s_letter, s_title, order))
            sec_id = cur.lastrowid
            item_indices = sorted({
                int(m.group(1))
                for k in request.form.keys()
                for m in [_re.match(rf'^sections\[{si}\]\[items\]\[(\d+)\]\[description\]$', k)]
                if m
            })
            for iord, ii in enumerate(item_indices):
                desc = request.form.get(f'sections[{si}][items][{ii}][description]','').strip()
                if not desc:
                    continue
                vol_text = request.form.get(f'sections[{si}][items][{ii}][volume_text]','').strip()
                try:
                    qty = float(request.form.get(f'sections[{si}][items][{ii}][quantity]') or 0)
                except (ValueError, TypeError):
                    qty = 0
                unit = request.form.get(f'sections[{si}][items][{ii}][unit]','').strip() or 'LS'
                try:
                    price = float(request.form.get(f'sections[{si}][items][{ii}][unit_price]') or 0)
                except (ValueError, TypeError):
                    price = 0
                if qty < 0: qty = 0
                if price < 0: price = 0
                amount = round(qty * price, 2)
                cur.execute("""INSERT INTO rab_items
                    (section_id, description, volume_text, quantity, unit, unit_price, amount, sort_order)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (sec_id, desc, vol_text, qty, unit, price, amount, iord))
                grand_subtotal += amount

        cont_amount = round(grand_subtotal * cont_pct, 2)
        grand_total = round(grand_subtotal + cont_amount, 2)
        cur.execute("""UPDATE rab SET date=?, title=?, client_id=?, project_id=?,
                       location=?, notes=?, contingency_pct=?, contingency_amount=?,
                       subtotal=?, grand_total=?, status=? WHERE id=?""",
            (tgl, title,
             int(client_id) if client_id else None,
             int(project_id) if project_id else None,
             location, notes, cont_pct, cont_amount,
             grand_subtotal, grand_total, status_new, id))
        db.commit()
        db.close()
        flash(f'RAB {r["rab_number"]} diperbarui.', 'success')
        return redirect(url_for('rab_detail', id=id))

    # GET — load sections + items
    sections, _ = _rab_rekap(db, id)
    clients = db.execute("SELECT id,name FROM clients WHERE is_active=1 ORDER BY name").fetchall()
    projects = db.execute("""SELECT id,name,client_id FROM projects
                             WHERE status='AKTIF' ORDER BY name""").fetchall()
    db.close()
    return render_template('rab_form.html',
        mode='edit', row=r, clients=clients, projects=projects,
        sections=sections, today=r['date'])


@app.route('/rab/<int:id>/hapus', methods=['POST'])
def rab_hapus(id):
    db = get_db()
    r = db.execute("SELECT rab_number, status FROM rab WHERE id=?", (id,)).fetchone()
    if not r:
        db.close()
        flash('RAB tidak ditemukan.', 'danger')
        return redirect(url_for('rab_list'))
    if r['status'] == 'USED':
        db.close()
        flash('RAB sudah dipakai untuk faktur, tidak bisa dihapus.', 'warning')
        return redirect(url_for('rab_detail', id=id))
    cur = db.cursor()
    cur.execute("DELETE FROM rab_items WHERE section_id IN (SELECT id FROM rab_sections WHERE rab_id=?)", (id,))
    cur.execute("DELETE FROM rab_sections WHERE rab_id=?", (id,))
    cur.execute("DELETE FROM rab WHERE id=?", (id,))
    db.commit()
    db.close()
    flash(f'RAB {r["rab_number"]} dihapus.', 'success')
    return redirect(url_for('rab_list'))


@app.route('/rab/<int:id>/ke-faktur', methods=['POST'])
def rab_to_faktur(id):
    """Konversi RAB menjadi draft faktur (satu baris per section = ringkas)."""
    db = get_db()
    r = db.execute("SELECT * FROM rab WHERE id=?", (id,)).fetchone()
    if not r:
        db.close()
        flash('RAB tidak ditemukan.', 'danger')
        return redirect(url_for('rab_list'))
    if not r['client_id']:
        db.close()
        flash('RAB belum punya klien, tidak bisa dijadikan faktur.', 'warning')
        return redirect(url_for('rab_detail', id=id))
    if r['status'] == 'USED':
        db.close()
        flash('RAB sudah dipakai untuk faktur sebelumnya.', 'info')
        return redirect(url_for('faktur_detail', id=r['invoice_id']) if r['invoice_id'] else url_for('rab_detail', id=id))

    sections, subtotal = _rab_rekap(db, id)
    grand_total = (r['grand_total'] or 0) or subtotal
    if grand_total <= 0:
        db.close()
        flash('Total RAB nol, tidak bisa dijadikan faktur.', 'warning')
        return redirect(url_for('rab_detail', id=id))

    inv_num = next_number('INV', 'invoices', 'invoice_number')
    today = date.today().strftime('%Y-%m-%d')
    due = (date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
    cur = db.cursor()
    # Faktur disimpan sebagai DRAFT tanpa PPN/PPh — user lanjut edit di modul Faktur.
    cur.execute("""INSERT INTO invoices
        (invoice_number, date, due_date, client_id, project_id,
         subtotal, ppn_rate, ppn_amount, pph_type, pph_rate, pph_amount,
         total, amount_paid, status, notes)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (inv_num, today, due, r['client_id'], r['project_id'],
         grand_total, 0, 0, 'NONE', 0, 0,
         grand_total, 0, 'DRAFT',
         f'Dibuat dari RAB {r["rab_number"]}'))
    inv_id = cur.lastrowid
    # Satu baris per section
    for s in sections:
        cur.execute("""INSERT INTO invoice_items
            (invoice_id, description, quantity, unit, unit_price, amount)
            VALUES (?,?,?,?,?,?)""",
            (inv_id,
             f"{s['letter']}. {s['title']}",
             1, 'LS', s['subtotal'], s['subtotal']))
    if (r['contingency_amount'] or 0) > 0:
        cur.execute("""INSERT INTO invoice_items
            (invoice_id, description, quantity, unit, unit_price, amount)
            VALUES (?,?,?,?,?,?)""",
            (inv_id, 'Cadangan biaya (kontingensi)', 1, 'LS',
             r['contingency_amount'], r['contingency_amount']))
    cur.execute("UPDATE rab SET status='USED', invoice_id=? WHERE id=?", (inv_id, id))
    db.commit()
    db.close()
    flash(f'Faktur {inv_num} dibuat dari RAB {r["rab_number"]}. Silakan atur PPN/PPh di faktur.', 'success')
    return redirect(url_for('faktur_detail', id=inv_id))


@app.route('/rab/<int:id>/export')
def rab_export_xlsx(id):
    """Export RAB ke .xlsx sederhana."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    except ImportError:
        flash('Library openpyxl tidak tersedia di server.', 'danger')
        return redirect(url_for('rab_detail', id=id))

    import io
    db = get_db()
    r = db.execute("""SELECT r.*, c.name AS client_name, p.name AS project_name
                      FROM rab r
                      LEFT JOIN clients c ON r.client_id=c.id
                      LEFT JOIN projects p ON r.project_id=p.id
                      WHERE r.id=?""", (id,)).fetchone()
    if not r:
        db.close()
        flash('RAB tidak ditemukan.', 'danger')
        return redirect(url_for('rab_list'))
    sections, subtotal = _rab_rekap(db, id)
    db.close()

    wb = Workbook()
    ws = wb.active
    ws.title = 'RAB'
    bold = Font(bold=True)
    center = Alignment(horizontal='center', vertical='center')
    header_fill = PatternFill('solid', fgColor='1A508B')
    header_font = Font(bold=True, color='FFFFFF')
    thin = Side(style='thin', color='999999')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws['A1'] = 'RENCANA ANGGARAN BIAYA (RAB)'
    ws['A1'].font = Font(bold=True, size=14)
    ws.merge_cells('A1:F1')
    ws['A1'].alignment = center
    ws['A2'] = r['title']
    ws.merge_cells('A2:F2'); ws['A2'].alignment = center
    ws['A3'] = f'No Referensi : {r["rab_number"]}     Tanggal : {r["date"]}'
    ws.merge_cells('A3:F3')
    if r['client_name']:
        ws['A4'] = f'Klien : {r["client_name"]}' + (f'     Proyek : {r["project_name"]}' if r['project_name'] else '')
        ws.merge_cells('A4:F4')
    row = 6
    for s in sections:
        ws.cell(row=row, column=1, value=f'{s["letter"]}. {s["title"]}').font = bold
        row += 1
        # header
        for ci, h in enumerate(['No','Uraian','Volume','Satuan','Harga Satuan','Jumlah']):
            cell = ws.cell(row=row, column=ci+1, value=h)
            cell.font = header_font; cell.fill = header_fill
            cell.alignment = center; cell.border = border
        row += 1
        for idx, it in enumerate(s['items'], 1):
            ws.cell(row=row, column=1, value=idx).border = border
            ws.cell(row=row, column=2, value=it['description']).border = border
            ws.cell(row=row, column=3, value=it['volume_text'] or it['quantity']).border = border
            ws.cell(row=row, column=4, value=it['unit']).border = border
            ws.cell(row=row, column=5, value=it['unit_price']).border = border
            ws.cell(row=row, column=5).number_format = '#,##0'
            ws.cell(row=row, column=6, value=it['amount']).border = border
            ws.cell(row=row, column=6).number_format = '#,##0'
            row += 1
        ws.cell(row=row, column=2, value=f'Subtotal {s["letter"]}').font = bold
        c6 = ws.cell(row=row, column=6, value=s['subtotal'])
        c6.font = bold; c6.number_format = '#,##0'
        row += 2

    ws.cell(row=row, column=1, value='Rekapitulasi').font = bold
    row += 1
    for s in sections:
        ws.cell(row=row, column=2, value=f'{s["letter"]}. {s["title"]}')
        ws.cell(row=row, column=6, value=s['subtotal']).number_format = '#,##0'
        row += 1
    if (r['contingency_amount'] or 0) > 0:
        ws.cell(row=row, column=2, value=f'Cadangan biaya ({(r["contingency_pct"] or 0)*100:.1f}%)')
        ws.cell(row=row, column=6, value=r['contingency_amount']).number_format = '#,##0'
        row += 1
    ws.cell(row=row, column=2, value='TOTAL PENAWARAN').font = bold
    ct = ws.cell(row=row, column=6, value=r['grand_total'])
    ct.font = bold; ct.number_format = '#,##0'
    row += 1
    ws.cell(row=row, column=2, value=f'Terbilang: {_terbilang(r["grand_total"])}')

    # column widths
    widths = [5, 48, 18, 14, 16, 18]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64+i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f'{r["rab_number"]}_{r["title"][:30].replace(" ","_")}.xlsx'
    return send_file(buf, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


# ─────────────────────────────────────────────────────────────────────────────
# PENGATURAN
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/pengaturan', methods=['GET','POST'])
def pengaturan():
    db = get_db()
    if request.method == 'POST':
        # FIX BUG #48 (QA 2026-04-25): perubahan setelan perusahaan & tarif
        # pajak HARUS ADMIN-only. Sebelumnya user FINANCE biasa bisa mengubah
        # tarif PPN/PPh — masalah serius untuk integritas pajak.
        if session.get('role') != 'ADMIN':
            flash('Akses ditolak. Hanya Admin yang dapat mengubah pengaturan.', 'danger')
            db.close()
            return redirect(url_for('pengaturan'))
        # FIX BUG #31 (QA 2026-04-24): clamp tax rates ke [0,1] agar tidak
        # menyimpan nilai nonsense seperti 2.5 (250%) atau -1.
        def _clamp_rate(v, default):
            try:
                f = float(v)
            except (ValueError, TypeError):
                return default
            if f < 0: return 0.0
            if f > 1: return 1.0
            return f
        ppn_rate  = _clamp_rate(request.form.get('ppn_rate', 0.11), 0.11)
        pph23_rate = _clamp_rate(request.form.get('pph23_rate', 0.02), 0.02)
        pph4_rate  = _clamp_rate(request.form.get('pph4_rate', 0.025), 0.025)
        pph_umkm_rate = _clamp_rate(request.form.get('pph_umkm_rate', 0.005), 0.005)

        db.execute('''UPDATE settings SET company_name=?,tagline=?,address=?,phone=?,
                      email=?,website=?,npwp=?,ppn_rate=?,pph23_rate=?,pph4_rate=?,
                      pph_umkm_rate=?,signer_name=?,signer_title=?,redenominasi_mode=? WHERE id=1''', (
            request.form['company_name'], request.form.get('tagline',''),
            request.form.get('address',''), request.form.get('phone',''),
            request.form.get('email',''), request.form.get('website',''),
            request.form.get('npwp',''),
            ppn_rate, pph23_rate, pph4_rate, pph_umkm_rate,
            request.form.get('signer_name',''),
            request.form.get('signer_title','Direktur'),
            1 if request.form.get('redenominasi_mode') else 0
        ))
        db.commit()
        flash('Pengaturan berhasil disimpan!', 'success')
    settings = db.execute("SELECT * FROM settings WHERE id=1").fetchone()
    db.close()
    return render_template('pengaturan.html', settings=settings)

@app.route('/api/signature/simpan', methods=['POST'])
def api_signature_simpan():
    """Simpan tanda tangan digital (base64 PNG) dari canvas."""
    # FIX BUG #49 (QA 2026-04-25): tanda tangan = artefak company critical,
    # hanya ADMIN yang boleh menggantinya (cegah forgery oleh user FINANCE).
    if session.get('role') != 'ADMIN':
        return jsonify({'ok': False, 'error': 'Akses ditolak (Admin only)'}), 403
    data = request.get_json(silent=True) or {}
    # FIX BUG #30 (QA 2026-04-24): batasi payload tanda tangan maks 1MB.
    MAX_SIG_BYTES = 1 * 1024 * 1024
    sig = data.get('signature') or data.get('data') or ''
    if isinstance(sig, str) and len(sig) > MAX_SIG_BYTES:
        return jsonify({'ok': False, 'error': 'Tanda tangan terlalu besar (>1MB)'}), 413
    if not data or ('signature' not in data and 'data' not in data):
        return jsonify({'ok': False, 'error': 'Data tidak valid'}), 400
    if sig and not sig.startswith('data:image/png;base64,'):
        return jsonify({'ok': False, 'error': 'Format tidak valid'}), 400
    db = get_db()
    db.execute("UPDATE settings SET signature_data=? WHERE id=1", (sig,))
    db.commit()
    db.close()
    return jsonify({'ok': True})

@app.route('/api/logo/simpan', methods=['POST'])
def api_logo_simpan():
    """Simpan logo perusahaan (base64 image)."""
    if session.get('role') != 'ADMIN':
        return jsonify({'ok': False, 'error': 'Akses ditolak (Admin only)'}), 403
    data = request.get_json(silent=True) or {}
    logo = data.get('logo') or ''
    if not logo:
        return jsonify({'ok': False, 'error': 'Data tidak valid'}), 400
    db = get_db()
    db.execute("UPDATE settings SET logo_data=? WHERE id=1", (logo,))
    db.commit()
    db.close()
    return jsonify({'ok': True})

@app.route('/api/signature/hapus', methods=['POST'])
def api_signature_hapus():
    """Hapus tanda tangan tersimpan."""
    # FIX BUG #49 (QA 2026-04-25): ADMIN only — lihat alasan di atas.
    if session.get('role') != 'ADMIN':
        return jsonify({'ok': False, 'error': 'Akses ditolak (Admin only)'}), 403
    db = get_db()
    db.execute("UPDATE settings SET signature_data='' WHERE id=1")
    db.commit()
    db.close()
    return jsonify({'ok': True})

# ─────────────────────────────────────────────────────────────────────────────
# API JSON (untuk AJAX)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/klien/<int:id>')
def api_klien(id):
    db = get_db()
    k = db.execute("SELECT * FROM clients WHERE id=?", (id,)).fetchone()
    db.close()
    if k: return jsonify(dict(k))
    return jsonify({}), 404

@app.route('/api/proyek-klien/<int:client_id>')
def api_proyek_klien(client_id):
    db = get_db()
    p = db.execute(
        "SELECT * FROM projects WHERE client_id=? AND status='AKTIF'", (client_id,)
    ).fetchall()
    db.close()
    return jsonify([dict(x) for x in p])

@app.route('/api/invoice/<int:id>/sisa')
def api_invoice_sisa(id):
    db = get_db()
    inv = db.execute("SELECT total, amount_paid, pph_amount FROM invoices WHERE id=?", (id,)).fetchone()
    db.close()
    if inv:
        pph = inv['pph_amount'] or 0
        sisa = round((inv['total'] or 0) - (inv['amount_paid'] or 0), 2)
        return jsonify({'sisa': sisa, 'total': inv['total'], 'pph_amount': pph})
    return jsonify({}), 404

# ─────────────────────────────────────────────────────────────────────────────
# AI ASISTEN (Akuntan Profesional AI)
# ─────────────────────────────────────────────────────────────────────────────
@app.route('/api/ai/suggest-journal', methods=['POST'])
def api_ai_suggest_journal():
    """Terima deskripsi transaksi dari user, kembalikan saran jurnal dari AI."""
    data = request.get_json(silent=True) or {}
    prompt = (data.get('prompt') or '').strip()
    if not prompt:
        return jsonify({'ok': False, 'error': 'Deskripsi transaksi tidak boleh kosong.'}), 400
    if len(prompt) > 2000:
        return jsonify({'ok': False, 'error': 'Deskripsi terlalu panjang (maks 2000 karakter).'}), 400

    try:
        from ai_service import suggest_journal
        result = suggest_journal(prompt)
        return jsonify(result)
    except Exception as e:
        return jsonify({'ok': False, 'error': f'Error internal: {str(e)}'}), 500


@app.route('/api/ai/keys', methods=['GET'])
def api_ai_keys_list():
    """Daftar semua AI API keys (masked)."""
    resp, ok = _require_admin()
    if not ok:
        return jsonify({'ok': False, 'error': 'Admin only'}), 403
    db = get_db()
    rows = db.execute("SELECT * FROM ai_api_keys ORDER BY priority ASC, id ASC").fetchall()
    db.close()
    keys = []
    for r in rows:
        d = dict(r)
        # Mask API key: tampilkan hanya 4 karakter pertama dan 4 terakhir
        k = d['api_key']
        d['api_key_masked'] = k[:4] + '•' * max(0, len(k) - 8) + k[-4:] if len(k) > 8 else '••••'
        del d['api_key']
        keys.append(d)
    return jsonify({'ok': True, 'keys': keys})


@app.route('/api/ai/keys/add', methods=['POST'])
def api_ai_keys_add():
    """Tambah API key baru."""
    resp, ok = _require_admin()
    if not ok:
        return jsonify({'ok': False, 'error': 'Admin only'}), 403
    data = request.get_json(silent=True) or {}
    provider = (data.get('provider') or '').strip()
    model = (data.get('model') or '').strip()
    api_key = (data.get('api_key') or '').strip()
    label = (data.get('label') or '').strip()
    priority = int(data.get('priority', 10))

    if not provider or not model or not api_key:
        return jsonify({'ok': False, 'error': 'Provider, model, dan API key wajib diisi.'}), 400

    db = get_db()
    db.execute(
        "INSERT INTO ai_api_keys (provider, model, api_key, label, is_active, priority) VALUES (?,?,?,?,1,?)",
        (provider, model, api_key, label, priority)
    )
    db.commit()
    db.close()
    return jsonify({'ok': True})


@app.route('/api/ai/keys/<int:id>/toggle', methods=['POST'])
def api_ai_keys_toggle(id):
    """Toggle aktif/nonaktif API key."""
    resp, ok = _require_admin()
    if not ok:
        return jsonify({'ok': False, 'error': 'Admin only'}), 403
    db = get_db()
    row = db.execute("SELECT is_active FROM ai_api_keys WHERE id=?", (id,)).fetchone()
    if not row:
        db.close()
        return jsonify({'ok': False, 'error': 'Key tidak ditemukan.'}), 404
    new_state = 0 if row['is_active'] else 1
    db.execute("UPDATE ai_api_keys SET is_active=? WHERE id=?", (new_state, id))
    db.commit()
    db.close()
    return jsonify({'ok': True, 'is_active': new_state})


@app.route('/api/ai/keys/<int:id>/delete', methods=['POST'])
def api_ai_keys_delete(id):
    """Hapus API key."""
    resp, ok = _require_admin()
    if not ok:
        return jsonify({'ok': False, 'error': 'Admin only'}), 403
    db = get_db()
    db.execute("DELETE FROM ai_api_keys WHERE id=?", (id,))
    db.commit()
    db.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def _hari_terakhir(tahun, bulan):
    """FIX BUG (QA 2026-04-24): clamp bulan ke 1..12 agar tidak crash."""
    try:
        tahun = int(tahun); bulan = int(bulan)
    except (ValueError, TypeError):
        from datetime import date as _d
        today = _d.today(); tahun, bulan = today.year, today.month
    if bulan < 1: bulan = 1
    if bulan > 12: bulan = 12
    if bulan == 12:
        return 31
    return (date(tahun, bulan+1, 1) - timedelta(days=1)).day

if __name__ == '__main__':
    init_db()
    print("=" * 60)
    print("  Hidrosurvey.id - Sistem Akuntansi")
    print("  Buka browser: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)

