"""
wsgi.py - Entry point untuk deployment produksi
Gunakan dengan: gunicorn wsgi:application
"""
from dotenv import load_dotenv
load_dotenv()

from database import init_db
init_db()

from app import app as application

if __name__ == '__main__':
    application.run()
