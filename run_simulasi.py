"""
run_simulasi.py - Script startup untuk Aplikasi Simulasi di port lain.
"""
import os
from app import app
from database import init_db

if __name__ == '__main__':
    print("=" * 60)
    print("  Mode Simulasi Hidrosurvey.id Aktif  ")
    print("=" * 60)
    print("  Menginisialisasi database simulasi...")
    init_db()
    
    port = int(os.environ.get("PORT", 5001))
    print(f"  Buka browser Anda:")
    print(f"  ► http://127.0.0.1:{port}")
    print("=" * 60)
    
    app.run(debug=False, host='127.0.0.1', port=port)
