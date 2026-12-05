import os
import shutil
import sqlite3
import random
from datetime import datetime, timedelta
from bs4 import BeautifulSoup

def run_simulation():
    # Setup paths
    live_db = 'hidrosurvey_akuntansi.db'
    sim_db = 'hidrosurvey_simulasi.db'
    report_file = 'simulasi_report.log'
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    if not os.path.exists(sim_db):
        if not os.path.exists(live_db):
            with open(report_file, 'a') as f: f.write(f"[{timestamp}] ERROR: Live database '{live_db}' not found.\n")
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
            client.post('/login', data={'username': 'admin', 'password': 'hidrosurvey2026'}, follow_redirects=True)
            
            random_id = random.randint(1000, 9999)
            date_today = datetime.now().strftime('%Y-%m-%d')
            
            # --- 1. BAGAN AKUN ---
            client.post('/akun/tambah', data={
                'code': f'110{random.randint(5,9)}', 
                'name': f'Bank Simulasi {random_id}',
                'type': 'ASSET', 'is_header': '0'
            }, follow_redirects=True)
            
            # --- 2. RAB & PROYEK ---
            client_name = f"Klien Simulasi {random_id}"
            client.post('/klien/tambah', data={'name': client_name, 'type': 'KORPORAT'}, follow_redirects=True)
            client_id = db.execute("SELECT id FROM clients WHERE name=?", (client_name,)).fetchone()['id']
            
            project_name = f"Proyek Kompleks {random_id}"
            client.post('/proyek/tambah', data={
                'name': project_name, 'client_id': client_id, 'service_type': 'GEOLISTRIK',
                'status': 'AKTIF', 'start_date': date_today, 'contract_value': '200000000'
            }, follow_redirects=True)
            project_id = db.execute("SELECT id FROM projects WHERE name=?", (project_name,)).fetchone()['id']
            
            # Buat RAB
            client.post('/rab/baru', data={
                'date': date_today, 'title': f'Penawaran {random_id}', 'client_id': client_id, 'project_id': project_id,
                'sections[0][letter]': 'A', 'sections[0][title]': 'Survey',
                'sections[0][items][0][description]': 'Data Acquisition',
                'sections[0][items][0][quantity]': '1', 'sections[0][items][0][unit_price]': '100000000'
            }, follow_redirects=True)
            rab_id = db.execute("SELECT id FROM rab WHERE project_id=? ORDER BY id DESC", (project_id,)).fetchone()['id']
            
            # Approve & Convert to Invoice
            client.post(f'/rab/{rab_id}/edit', data={
                'date': date_today, 'title': f'Penawaran {random_id}', 'client_id': client_id, 'project_id': project_id, 'status': 'FINAL',
                'sections[0][letter]': 'A', 'sections[0][title]': 'Survey',
                'sections[0][items][0][description]': 'Data Acquisition',
                'sections[0][items][0][quantity]': '1', 'sections[0][items][0][unit_price]': '100000000'
            }, follow_redirects=True)
            client.post(f'/rab/{rab_id}/ke-faktur', follow_redirects=True)
            
            invoice_row = db.execute("SELECT id, total FROM invoices WHERE project_id=? ORDER BY id DESC", (project_id,)).fetchone()
            invoice_id = invoice_row['id']
            invoice_total = invoice_row['total']
            
            # --- 3. PEMBAYARAN TERMIN ---
            # DP (25%)
            client.post(f'/pembayaran/catat?invoice_id={invoice_id}', data={
                'invoice_id': invoice_id, 'date': date_today, 'amount': str(invoice_total * 0.25),
                'payment_method': 'TRANSFER', 'bank_account': 'BCA', 'notes': 'DP Simulasi'
            }, follow_redirects=True)
            
            # Termin 1 (25%)
            client.post(f'/pembayaran/catat?invoice_id={invoice_id}', data={
                'invoice_id': invoice_id, 'date': date_today, 'amount': str(invoice_total * 0.25),
                'payment_method': 'TRANSFER', 'bank_account': 'MANDIRI', 'notes': 'Termin 1 Simulasi'
            }, follow_redirects=True)
            
            # --- 4. PENGELUARAN ---
            acc_ops = db.execute("SELECT id FROM accounts WHERE code='5101'").fetchone()['id']
            client.post('/pengeluaran/tambah', data={
                'date': date_today, 'account_id': acc_ops, 'project_id': project_id,
                'amount': '20000000', 'description': 'Ops Lapangan', 'payment_method': 'CASH', 'bank_account': 'KAS'
            }, follow_redirects=True)
            
            # --- 5. VALIDASI ---
            response = client.get(f'/laporan/neraca?tahun={datetime.now().year}&bulan={datetime.now().month}')
            is_balanced = "Neraca Balance" in response.data.decode('utf-8')
            
            # --- 6. UPDATE LOG BELAJAR AKUNTANSI ---
            learn_md_path = 'BELAJAR_AKUNTANSI_LOG.md'
            if os.path.exists(learn_md_path):
                with open(learn_md_path, 'a') as f:
                    # 1. Invoice
                    f.write(f"| {date_today} | Mengirim tagihan (Faktur) ke {client_name} | (D) Piutang Klien, (K) Pendapatan Jasa | Kita memberikan jasa, jadi pendapatan bertambah (Kredit). Klien belum bayar, jadi hak tagih/piutang kita bertambah (Debit). |\n")
                    # 2. DP
                    f.write(f"| {date_today} | Menerima DP 25% via BCA | (D) Bank BCA, (K) Piutang Klien | Uang masuk ke bank (Aset bertambah = Debit). Karena sudah bayar sebagian, hak tagih/piutang kita ke klien berkurang (Kredit). |\n")
                    # 3. Termin 1
                    f.write(f"| {date_today} | Menerima pembayaran Termin 1 via Mandiri | (D) Bank Mandiri, (K) Piutang Klien | Prinsipnya sama dengan DP. Aset bank bertambah (Debit) dan piutang berkurang (Kredit). |\n")
                    # 4. Expense
                    f.write(f"| {date_today} | Membayar biaya operasional lapangan | (D) Beban Ops, (K) Kas | Kita mengeluarkan uang (Aset berkurang = Kredit) untuk membiayai operasional (Beban bertambah = Debit). |\n")

            # --- 7. UPDATE LOG MARKDOWN SISTEM ---
            log_md_path = 'LOG_SIMULASI_SYSTEM.md'
            if os.path.exists(log_md_path):
                log_entry = f"| {timestamp} | {'Berhasil' if is_balanced else 'Gagal'} | RAB->Inv->Pay->Exp | {'Balance' if is_balanced else 'Unbalanced'} |\n"
                with open(log_md_path, 'a') as f:
                    # Cek jika tabel histori sudah ada, jika belum tambahkan header
                    with open(log_md_path, 'r') as fr:
                        content = fr.read()
                    if "## 6. Histori Log Harian" not in content:
                        f.write("\n## 6. Histori Log Harian\n")
                        f.write("| Waktu | Status | Alur Kerja | Catatan Neraca |\n")
                        f.write("| :--- | :--- | :--- | :--- |\n")
                    f.write(log_entry)
            
            status = "SUCCESS" if is_balanced else "FAILED"
            msg = f"[{timestamp}] DAILY SIMULATION {status}: Full workflow (RAB, Inv, Multi-Termin, CoA) completed. Neraca Balanced: {is_balanced}.\n"
            with open(report_file, 'a') as f: f.write(msg)
            print(msg.strip())

    except Exception as e:
        with open(report_file, 'a') as f: f.write(f"[{timestamp}] ERROR: {str(e)}\n")
        print(f"ERROR: {str(e)}")

if __name__ == '__main__':
    run_simulation()


