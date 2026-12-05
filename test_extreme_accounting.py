import os
import sqlite3
from bs4 import BeautifulSoup

# Gunakan database terpisah untuk pengujian ekstrem
os.environ['DB_PATH'] = 'test_extreme.db'
if os.path.exists('test_extreme.db'):
    os.remove('test_extreme.db')

from app import app
from database import init_db, get_db

app.config['TESTING'] = True
app.config['WTF_CSRF_ENABLED'] = False
client = app.test_client()

def check_neraca(tahun, bulan, step_name):
    response = client.get(f'/laporan/neraca?tahun={tahun}&bulan={bulan}')
    html = response.data.decode('utf-8')
    soup = BeautifulSoup(html, 'html.parser')
    
    print(f"\n[{step_name}] NERACA PER {tahun}-{bulan:02d}")
    if "Neraca Balance" in html:
        print(" => STATUS: BALANCE")
    else:
        print(" => STATUS: TIDAK BALANCE (CRITICAL ERROR!)")
        
    amounts = soup.find_all('span', class_='amount')
    for a in amounts:
        parent = a.find_parent('div')
        text = parent.text.replace('\n', ' ').strip().replace('\u2212', '-')
        if any(keyword in text.upper() for keyword in ["TOTAL", "LABA", "PENYUSUTAN"]):
            # Filter baris yang relevan untuk inspeksi
            print(f"    {text}")

def run_extreme_tests():
    init_db()
    with app.app_context():
        db = get_db()
        
        # --- LOGIN ---
        client.post('/login', data={'username': 'admin', 'password': 'hidrosurvey2026'}, follow_redirects=True)
        
        # --- SETUP KLIEN & PROYEK (2025) ---
        client.post('/klien/tambah', data={
            'name': 'Bapak Joko (Individu)', 'type': 'INDIVIDU',
            'contact_person': 'Joko', 'phone': '0811', 'email': 'j@ko.com',
            'address': '-', 'npwp': '-', 'notes': ''
        }, follow_redirects=True)
        client_id_joko = db.execute("SELECT id FROM clients WHERE name='Bapak Joko (Individu)'").fetchone()['id']

        client.post('/proyek/tambah', data={
            'name': 'Topografi Lintas Tahun', 'client_id': client_id_joko,
            'service_type': 'TOPOGRAFI', 'status': 'AKTIF',
            'start_date': '2025-11-01', 'end_date': '2025-12-15',
            'location': 'Bogor', 'contract_value': '80000000', 'description': ''
        }, follow_redirects=True)
        proj_joko = db.execute("SELECT id FROM projects WHERE name='Topografi Lintas Tahun'").fetchone()['id']

        # ==========================================
        # SKENARIO 1: LINTAS TAHUN (CROSS-YEAR CUTOFF)
        # ==========================================
        print("\n--- SKENARIO 1: CROSS YEAR ---")
        # Faktur diterbitkan Desember 2025 (Pengakuan Pendapatan di 2025)
        client.post('/faktur/buat', data={
            'client_id': client_id_joko, 'project_id': proj_joko,
            'date': '2025-12-20', 'due_date': '2026-01-20',
            'ppn_rate': '0', 'pph_type': 'NON_PPH', # Individu tanpa PPh pemotongan
            'notes': 'Faktur 2025',
            'item_desc[]': 'Jasa Topografi', 'item_qty[]': '1', 'item_unit[]': 'LS', 'item_price[]': '80000000'
        }, follow_redirects=True)
        inv_joko = db.execute("SELECT id FROM invoices WHERE client_id=?", (client_id_joko,)).fetchone()['id']

        # Cek Neraca Desember 2025 (Harusnya Laba Berjalan 2025 = 80 Juta)
        check_neraca(2025, 12, "Akhir 2025")

        # Pembayaran terjadi di Januari 2026
        client.post(f'/pembayaran/catat?invoice_id={inv_joko}', data={
            'invoice_id': inv_joko, 'date': '2026-01-15', 'amount': '80000000',
            'payment_method': 'TRANSFER', 'bank_account': 'BCA',
            'reference': 'TF-2026', 'notes': 'Lunas di 2026'
        }, follow_redirects=True)

        # Cek Neraca Januari 2026
        # Laba 80 Juta dari 2025 harusnya pindah ke "Laba Ditahan Historis" (bukan Laba Tahun Berjalan)
        check_neraca(2026, 1, "Awal 2026 (Pelunasan)")


        # ==========================================
        # SKENARIO 2: PEMBELIAN ASET & PENYUSUTAN
        # ==========================================
        print("\n--- SKENARIO 2: ASET & PENYUSUTAN ---")
        # Beli aset: Mesin Geolistrik 50 Juta (via Jurnal Umum karena ini kapitalisasi, bukan beban)
        acc_aset_mesin = db.execute("SELECT id FROM accounts WHERE code='1401'").fetchone()['id'] # Peralatan & Mesin
        acc_kas_mandiri = db.execute("SELECT id FROM accounts WHERE code='1104'").fetchone()['id'] # Mandiri
        client.post('/jurnal/tambah', data={
            'date': '2026-02-01', 'reference': 'INV-AL-001', 'description': 'Beli Mesin Geolistrik',
            'account_id[]': [str(acc_aset_mesin), str(acc_kas_mandiri)],
            'debit[]': ['50000000', '0'],
            'credit[]': ['0', '50000000']
        }, follow_redirects=True)

        # Cek Neraca (Aset Tetap harus nambah 50 Juta)
        check_neraca(2026, 2, "Setelah Beli Aset")

        # Jurnal Penyusutan (Manual Jurnal Umum)
        # Debit: Beban Penyusutan (5207), Kredit: Akumulasi Penyusutan (1490)
        acc_beban_penyusutan = db.execute("SELECT id FROM accounts WHERE code='5207'").fetchone()['id']
        acc_akum_penyusutan = db.execute("SELECT id FROM accounts WHERE code='1490'").fetchone()['id']
        client.post('/jurnal/tambah', data={
            'date': '2026-02-28', 'reference': 'PENY-001', 'description': 'Penyusutan Feb 2026',
            'account_id[]': [str(acc_beban_penyusutan), str(acc_akum_penyusutan)],
            'debit[]': ['1000000', '0'],
            'credit[]': ['0', '1000000']
        }, follow_redirects=True)

        check_neraca(2026, 2, "Setelah Penyusutan Aset")


        # ==========================================
        # SKENARIO 3: HUMAN ERROR & VOID REVERSAL
        # ==========================================
        print("\n--- SKENARIO 3: VOID / PEMBATALAN ---")
        acc_bensin = db.execute("SELECT id FROM accounts WHERE code='5203'").fetchone()['id'] # Transport/Bensin
        # Salah ketik pengeluaran bensin 50 Juta (pakai KAS TUNAI 1101)
        client.post('/pengeluaran/tambah', data={
            'date': '2026-03-05', 'account_id': acc_bensin, 'project_id': '',
            'amount': '50000000', # WADUH! 50 Juta malah
            'description': 'Bensin Survei', 'payment_method': 'CASH', 'bank_account': '',
            'vendor': 'SPBU', 'receipt_number': '', 'notes': 'Salah input'
        }, follow_redirects=True)
        
        # Cek id pengeluaran terakhir
        exp_id = db.execute("SELECT id FROM expenses ORDER BY id DESC LIMIT 1").fetchone()['id']
        check_neraca(2026, 3, "Sebelum Dibatalkan (Kas Kosong/Minus)")

        # Akuntan menyadari dan menghapus (VOID)
        client.post(f'/pengeluaran/{exp_id}/hapus', follow_redirects=True)
        
        check_neraca(2026, 3, "Setelah Jurnal Pembalik (Reversal)")


        # ==========================================
        # SKENARIO 4: FAKTUR PPh FINAL Psl 4(2)
        # ==========================================
        print("\n--- SKENARIO 4: PPh FINAL ---")
        client.post('/klien/tambah', data={
            'name': 'PT Bangun Persada', 'type': 'KORPORAT',
            'contact_person': 'Ahmad', 'phone': '081', 'email': 'a@a.com',
            'address': '-', 'npwp': '-', 'notes': ''
        }, follow_redirects=True)
        client_id_bp = db.execute("SELECT id FROM clients WHERE name='PT Bangun Persada'").fetchone()['id']

        client.post('/proyek/tambah', data={
            'name': 'Sumur Bor Konstruksi', 'client_id': client_id_bp,
            'service_type': 'SUMUR_BOR', 'status': 'AKTIF',
            'start_date': '2026-04-01', 'end_date': '2026-04-10',
            'location': 'Jakarta', 'contract_value': '200000000', 'description': ''
        }, follow_redirects=True)
        proj_bp = db.execute("SELECT id FROM projects WHERE name='Sumur Bor Konstruksi'").fetchone()['id']

        # PPh 4(2) Final
        client.post('/faktur/buat', data={
            'client_id': client_id_bp, 'project_id': proj_bp,
            'date': '2026-04-15', 'due_date': '2026-05-15',
            'ppn_rate': '0.11', 'pph_type': 'PPH4', 
            'notes': 'Tagihan Konstruksi',
            'item_desc[]': 'Konstruksi Sumur Bor', 'item_qty[]': '1', 'item_unit[]': 'LS', 'item_price[]': '200000000'
        }, follow_redirects=True)
        inv_bp = db.execute("SELECT id FROM invoices WHERE client_id=?", (client_id_bp,)).fetchone()['id']

        # Lunas!
        client.post(f'/pembayaran/catat?invoice_id={inv_bp}', data={
            'invoice_id': inv_bp, 'date': '2026-04-20', 'amount': '217000000', # 200M + 22M PPN - 5M PPh Final = 217M
            'payment_method': 'TRANSFER', 'bank_account': 'MANDIRI',
            'reference': 'TF-FINAL', 'notes': 'Lunas PPh Final'
        }, follow_redirects=True)

        check_neraca(2026, 4, "Post-PPh Final")
        
        # Verify specific PPh Final Journal (Pajak Dibayar Dimuka PPh Final)
        print("\nVerifikasi Akun PPh Final (Seharusnya ada di Aset Lancar Lainnya):")
        # In this system, PPh 4(2) goes to account 1305. Let's check it.
        bal = db.execute('''SELECT COALESCE(SUM(je.debit-je.credit),0) as b 
                            FROM journal_entries je JOIN accounts a ON je.account_id=a.id 
                            WHERE a.code='1305' ''').fetchone()['b']
        print(f"Saldo PPh Pasal 4(2) Dibayar Dimuka: Rp {bal:,.2f}")

if __name__ == '__main__':
    run_extreme_tests()
