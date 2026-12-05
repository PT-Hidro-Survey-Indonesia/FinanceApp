@echo off
echo Memulai Aplikasi Hidrosurvey Akuntansi (Mode Simulasi)
echo Database: hidrosurvey_simulasi.db
echo Port: 5001
echo.
set DB_PATH=hidrosurvey_simulasi.db
set PORT=5001
set PYTHONIOENCODING=utf-8
python run_simulasi.py
pause
