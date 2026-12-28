@echo off
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo Menyiapkan aplikasi untuk pertama kali. Butuh internet...
  py -3 -m venv venv || python -m venv venv
  if errorlevel 1 ( echo Python belum terpasang. Unduh di https://www.python.org & pause & exit /b 1 )
)
if not exist venv\siap.txt (
  venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 ( echo Pemasangan gagal. Cek koneksi internet. & pause & exit /b 1 )
  echo ok> venv\siap.txt
)
if not exist pengaturan.env copy pengaturan.contoh.env pengaturan.env >nul
venv\Scripts\python.exe app\server.py
pause
