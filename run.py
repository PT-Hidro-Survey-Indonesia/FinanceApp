"""
run.py - Script startup Sistem Akuntansi Hidrosurvey.id
Jalankan dengan: python run.py
Buka browser: http://127.0.0.1:5000
"""
from app import app
from database import init_db

if __name__ == '__main__':
    print("=" * 60)
    print("  ██╗  ██╗██╗   ██╗██████╗ ██████╗  ██████╗ ")
    print("  ██║  ██║╚██╗ ██╔╝██╔══██╗██╔══██╗██╔═══██╗")
    print("  ███████║ ╚████╔╝ ██║  ██║██████╔╝██║   ██║")
    print("  ██╔══██║  ╚██╔╝  ██║  ██║██╔══██╗██║   ██║")
    print("  ██║  ██║   ██║   ██████╔╝██║  ██║╚██████╔╝")
    print("  ╚═╝  ╚═╝   ╚═╝   ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ")
    print()
    print("  Sistem Akuntansi — Hidrosurvey.id")
    print("  Konsultan Hidrogeologi Spesialis Air Tanah")
    print("=" * 60)
    print()
    print("  Menginisialisasi database...")
    init_db()
    print("  Database siap!")
    print()
    print("  Buka browser Anda:")
    print("  ► http://127.0.0.1:5000")
    print()
    print("  Tekan CTRL+C untuk menghentikan server")
    print("=" * 60)
    app.run(debug=False, host='127.0.0.1', port=5000)
