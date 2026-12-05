import os
import sqlite3
from bs4 import BeautifulSoup
from datetime import date

# Set DB to test memory or a file
os.environ['DB_PATH'] = 'test_qa.db'

# Remove test db if exists
if os.path.exists('test_qa.db'):
    os.remove('test_qa.db')

from app import app
from database import init_db, get_db

app.config['TESTING'] = True
app.config['WTF_CSRF_ENABLED'] = False
client = app.test_client()

def run_tests():
    init_db()
    with app.app_context():
        db = get_db()
        
        # 1. Login as Admin
        response = client.post('/login', data={
            'username': 'admin',
            'password': 'hidrosurvey2026'
        }, follow_redirects=True)
        
        # 2. Add PT Client
        response = client.post('/klien/tambah', data={
            'name': 'PT XYZ Corp',
            'type': 'KORPORAT',
            'contact_person': 'Budi',
            'phone': '08123456789',
            'email': 'budi@xyz.com',
            'address': 'Jl. Sudirman',
            'npwp': '12.345.678.9-000.000',
            'notes': ''
        }, follow_redirects=True)
        
        client_row = db.execute("SELECT id, code FROM clients WHERE name='PT XYZ Corp'").fetchone()
        client_id = client_row['id']
        print(f"Klien PT XYZ Corp berhasil dibuat dengan ID: {client_id}")

        # 3. Add Project
        response = client.post('/proyek/tambah', data={
            'name': 'Survei Geolistrik XYZ',
            'client_id': client_id,
            'service_type': 'GEOLISTRIK',
            'status': 'AKTIF',
            'start_date': '2026-05-01',
            'end_date': '2026-05-15',
            'location': 'Jakarta',
            'contract_value': '100000000',
            'description': ''
        }, follow_redirects=True)
        
        project_row = db.execute("SELECT id FROM projects WHERE name='Survei Geolistrik XYZ'").fetchone()
        project_id = project_row['id']
        print(f"Proyek Survei Geolistrik XYZ berhasil dibuat dengan ID: {project_id}")

        # 4. Create Invoice
        # Subtotal 100M, PPN 11%, PPh 23 (2%)
        response = client.post('/faktur/buat', data={
            'client_id': client_id,
            'project_id': project_id,
            'date': '2026-05-05',
            'due_date': '2026-06-05',
            'ppn_rate': '0.11',
            'pph_type': 'PPH23',
            'notes': 'Tagihan Termin 1',
            'item_desc[]': 'Jasa Survei Geolistrik',
            'item_qty[]': '1',
            'item_unit[]': 'LS',
            'item_price[]': '100000000'
        }, follow_redirects=True)

        inv_row = db.execute("SELECT id, total, status FROM invoices WHERE client_id=?", (client_id,)).fetchone()
        inv_id = inv_row['id']
        print(f"Faktur dibuat. Total Tagihan: {inv_row['total']} | Status: {inv_row['status']}")

        # Verifikasi Jurnal Faktur
        jurnal_inv = db.execute("SELECT * FROM journals WHERE reference=(SELECT invoice_number FROM invoices WHERE id=?)", (inv_id,)).fetchone()
        entries = db.execute("SELECT je.*, a.name, a.code FROM journal_entries je JOIN accounts a ON je.account_id=a.id WHERE journal_id=?", (jurnal_inv['id'],)).fetchall()
        print("Jurnal Penjualan:")
        for e in entries:
            print(f" - [{e['code']}] {e['name']}: DR {e['debit']} | CR {e['credit']}")

        # 5. Payment DP 50M
        response = client.post(f'/pembayaran/catat?invoice_id={inv_id}', data={
            'invoice_id': inv_id,
            'date': '2026-05-06',
            'amount': '50000000',
            'payment_method': 'TRANSFER',
            'bank_account': 'MANDIRI',
            'reference': 'TF-MANDIRI-123',
            'notes': 'DP 50%'
        }, follow_redirects=True)

        inv_row = db.execute("SELECT amount_paid, status FROM invoices WHERE id=?", (inv_id,)).fetchone()
        print(f"Pembayaran DP masuk. Amount Paid: {inv_row['amount_paid']} | Status: {inv_row['status']}")

        # 6. Payment Pelunasan 59M
        response = client.post(f'/pembayaran/catat?invoice_id={inv_id}', data={
            'invoice_id': inv_id,
            'date': '2026-05-10',
            'amount': '59000000',
            'payment_method': 'TRANSFER',
            'bank_account': 'BCA',
            'reference': 'TF-BCA-999',
            'notes': 'Pelunasan'
        }, follow_redirects=True)

        inv_row = db.execute("SELECT amount_paid, status FROM invoices WHERE id=?", (inv_id,)).fetchone()
        print(f"Pelunasan masuk. Amount Paid: {inv_row['amount_paid']} | Status: {inv_row['status']}")

        # 7. Pengeluaran Sewa Alat (15M) & Internet (1M)
        acc_sewa = db.execute("SELECT id FROM accounts WHERE code='5102'").fetchone()['id']
        response = client.post('/pengeluaran/tambah', data={
            'date': '2026-05-11',
            'account_id': acc_sewa,
            'project_id': project_id,
            'amount': '15000000',
            'description': 'Sewa Alat Geolistrik',
            'payment_method': 'TRANSFER',
            'bank_account': 'BCA',
            'vendor': 'CV Alat',
            'receipt_number': 'INV-ALT-001',
            'notes': ''
        }, follow_redirects=True)

        acc_internet = db.execute("SELECT id FROM accounts WHERE code='5204'").fetchone()['id']
        response = client.post('/pengeluaran/tambah', data={
            'date': '2026-05-12',
            'account_id': acc_internet,
            'amount': '1000000',
            'description': 'Internet Kantor',
            'payment_method': 'TRANSFER',
            'bank_account': 'BCA',
            'vendor': 'Telkom',
            'receipt_number': '',
            'notes': ''
        }, follow_redirects=True)

        print("Pengeluaran operasional dicatat.")

        # 8. Check Neraca Balance Logic
        response = client.get('/laporan/neraca?tahun=2026&bulan=5')
        html = response.data.decode('utf-8')
        
        if "Neraca Balance" in html:
            print("NERACA STATUS: BALANCE!")
        else:
            print("NERACA STATUS: TIDAK BALANCE!")
            
        soup = BeautifulSoup(html, 'html.parser')
        amounts = soup.find_all('span', class_='amount')
        for a in amounts:
            parent = a.find_parent('div')
            text = parent.text.replace('\n', ' ').strip()
            # Only print lines with TOTAL or Laba
            if "TOTAL" in text.upper() or "Laba" in text:
                print(f" -> {text}")

if __name__ == '__main__':
    run_tests()
