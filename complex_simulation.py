import os
import shutil
import sqlite3
import random
from datetime import datetime, timedelta
from bs4 import BeautifulSoup

def run_complex_simulation():
    # Setup paths
    live_db = 'hidrosurvey_akuntansi.db'
    sim_db = 'hidrosurvey_simulasi.db'
    report_file = 'simulasi_report.log'
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    if not os.path.exists(sim_db):
        if not os.path.exists(live_db):
            print(f"[{timestamp}] ERROR: Live database '{live_db}' not found.")
            return
        shutil.copy2(live_db, sim_db)
    
    os.environ['DB_PATH'] = sim_db
    
    try:
        from app import app
        from database import get_db
        
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        client = app.test_client()
        
        with app.app_context():
            db = get_db()
            
            # Login as Admin
            client.post('/login', data={'username': 'admin', 'password': 'hidrosurvey2026'}, follow_redirects=True)
            
            # --- 1. BAGAN AKUN (CHART OF ACCOUNTS) ---
            # Tambah akun baru untuk simulasi
            random_id = random.randint(100, 999)
            client.post('/akun/tambah', data={
                'code': f'1109', 
                'name': f'Kas Kecil Simulasi {random_id}',
                'type': 'ASSET',
                'parent_id': '',
                'is_header': '0',
                'notes': 'Dibuat oleh simulasi otomatis'
            }, follow_redirects=True)
            print(f"[{timestamp}] 1. Akun baru 1109 ditambahkan.")

            # --- 2. RAB WORKFLOW ---
            # Tambah Klien & Proyek
            client_name = f"PT Simulasi Kontrak {random_id}"
            client.post('/klien/tambah', data={
                'name': client_name,
                'type': 'KORPORAT',
                'contact_person': 'Budi Simulasi',
                'phone': '0812345678',
                'email': 'budi@simulasi.com',
                'address': 'Gedung Simulasi Lt. 21',
                'npwp': '01.234.567.8-901.000'
            }, follow_redirects=True)
            
            client_row = db.execute("SELECT id FROM clients WHERE name=?", (client_name,)).fetchone()
            client_id = client_row['id']
            
            project_name = f"Proyek Multitermin {random_id}"
            client.post('/proyek/tambah', data={
                'name': project_name,
                'client_id': client_id,
                'service_type': 'GEOLISTRIK',
                'status': 'AKTIF',
                'start_date': datetime.now().strftime('%Y-%m-%d'),
                'end_date': (datetime.now() + timedelta(days=60)).strftime('%Y-%m-%d'),
                'location': 'Site Simulasi',
                'contract_value': '150000000',
                'description': 'Simulasi alur RAB ke Invoice'
            }, follow_redirects=True)
            
            project_row = db.execute("SELECT id FROM projects WHERE name=?", (project_name,)).fetchone()
            project_id = project_row['id']
            
            # Buat RAB
            # Format form RAB: sections[0][letter], sections[0][title], sections[0][items][0][description], etc.
            rab_data = {
                'date': datetime.now().strftime('%Y-%m-%d'),
                'title': f'Penawaran Survei Kompleks {random_id}',
                'client_id': client_id,
                'project_id': project_id,
                'location': 'Site A',
                'contingency_pct': '0.05',
                'sections[0][letter]': 'A',
                'sections[0][title]': 'Pekerjaan Lapangan',
                'sections[0][items][0][description]': 'Mobilisasi Alat',
                'sections[0][items][0][quantity]': '1',
                'sections[0][items][0][unit]': 'LS',
                'sections[0][items][0][unit_price]': '50000000',
                'sections[1][letter]': 'B',
                'sections[1][title]': 'Analisis Data',
                'sections[1][items][0][description]': 'Laporan Akhir',
                'sections[1][items][0][quantity]': '1',
                'sections[1][items][0][unit]': 'LS',
                'sections[1][items][0][unit_price]': '50000000'
            }
            client.post('/rab/baru', data=rab_data, follow_redirects=True)
            
            rab_row = db.execute("SELECT id FROM rab WHERE project_id=? ORDER BY id DESC", (project_id,)).fetchone()
            rab_id = rab_row['id']
            print(f"[{timestamp}] 2. RAB berhasil dibuat (ID: {rab_id}).")
            
            # Approve RAB (Update status ke FINAL)
            client.post(f'/rab/{rab_id}/edit', data={
                'date': datetime.now().strftime('%Y-%m-%d'),
                'title': f'Penawaran Survei Kompleks {random_id}',
                'client_id': client_id,
                'project_id': project_id,
                'status': 'FINAL',
                'sections[0][letter]': 'A',
                'sections[0][title]': 'Pekerjaan Lapangan',
                'sections[0][items][0][description]': 'Mobilisasi Alat',
                'sections[0][items][0][quantity]': '1',
                'sections[0][items][0][unit]': 'LS',
                'sections[0][items][0][unit_price]': '50000000',
                'sections[1][letter]': 'B',
                'sections[1][title]': 'Analisis Data',
                'sections[1][items][0][description]': 'Laporan Akhir',
                'sections[1][items][0][quantity]': '1',
                'sections[1][items][0][unit]': 'LS',
                'sections[1][items][0][unit_price]': '50000000'
            }, follow_redirects=True)
            
            # Konversi RAB ke Faktur
            client.post(f'/rab/{rab_id}/ke-faktur', follow_redirects=True)
            
            invoice_row = db.execute("SELECT id, total FROM invoices WHERE project_id=? ORDER BY id DESC", (project_id,)).fetchone()
            invoice_id = invoice_row['id']
            invoice_total = invoice_row['total']
            print(f"[{timestamp}] 3. RAB dikonversi ke Faktur (Total: {invoice_total}).")

            # --- 3. MULTI-TERMIN PAYMENTS ---
            # DP 20%
            dp_amount = invoice_total * 0.2
            client.post(f'/pembayaran/catat?invoice_id={invoice_id}', data={
                'invoice_id': invoice_id,
                'date': datetime.now().strftime('%Y-%m-%d'),
                'amount': str(dp_amount),
                'payment_method': 'TRANSFER',
                'bank_account': 'BCA',
                'reference': f'DP-{random_id}',
                'notes': 'Pembayaran DP 20%'
            }, follow_redirects=True)
            print(f"[{timestamp}] 4. Pembayaran DP 20% dicatat.")
            
            # Termin 1 (30%)
            t1_amount = invoice_total * 0.3
            client.post(f'/pembayaran/catat?invoice_id={invoice_id}', data={
                'invoice_id': invoice_id,
                'date': (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d'),
                'amount': str(t1_amount),
                'payment_method': 'TRANSFER',
                'bank_account': 'MANDIRI',
                'reference': f'T1-{random_id}',
                'notes': 'Pembayaran Termin 1'
            }, follow_redirects=True)
            print(f"[{timestamp}] 5. Pembayaran Termin 1 dicatat.")

            # --- 4. PENERIMAAN KAS / PENGELUARAN ---
            # Simulasi pengeluaran operasional proyek
            acc_ops = db.execute("SELECT id FROM accounts WHERE code='5101'").fetchone()['id']
            client.post('/pengeluaran/tambah', data={
                'date': datetime.now().strftime('%Y-%m-%d'),
                'account_id': acc_ops,
                'project_id': project_id,
                'amount': '15000000',
                'description': 'Biaya operasional lapangan',
                'payment_method': 'CASH',
                'bank_account': 'KAS',
                'vendor': 'Vendor Lokal',
                'notes': 'Biaya makan & transport'
            }, follow_redirects=True)
            print(f"[{timestamp}] 6. Pengeluaran operasional dicatat.")

            # --- 5. PERSISTENCE CHECK ---
            year = datetime.now().year
            month = datetime.now().month
            response = client.get(f'/laporan/neraca?tahun={year}&bulan={month}')
            html = response.data.decode('utf-8')
            
            is_balanced = "Neraca Balance" in html
            status = "SUCCESS" if is_balanced else "FAILED"
            msg = f"[{timestamp}] COMPLEX SIMULATION {status}: Full workflow (RAB->Inv->Termin->CoA) completed. Neraca Balanced: {is_balanced}.\n"
            
            with open(report_file, 'a') as f:
                f.write(msg)
            print(msg.strip())

    except Exception as e:
        error_msg = f"[{timestamp}] ERROR during complex simulation: {str(e)}\n"
        with open(report_file, 'a') as f:
            f.write(error_msg)
        print(error_msg.strip())

if __name__ == '__main__':
    run_complex_simulation()
