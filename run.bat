@echo off
title He Thong An Ninh - Bang Dieu Khien Giam Sat
echo.
echo  ======================================================
echo   HE THONG AN NINH
echo   Bang Dieu Khien Giam Sat va Canh Bao
echo  ======================================================
echo.

cd /d "%~dp0"

if not exist ".venv" (
    echo [*] Dang tao moi truong ao Python...
    python -m venv .venv
    echo [OK] Da tao moi truong ao thanh cong.
    echo.
)

echo [*] Dang kich hoat moi truong ao...
call .venv\Scripts\activate.bat

echo [*] Kiem tra cai dat va nang cap thu vien...
pip install -r requirements.txt
echo [OK] Tat ca cac thu vien da duoc cai dat day du.
echo.

echo [*] Dang khoi chay he thong giam sat an ninh...
echo [*] Vui long truy cap: http://localhost:5000
echo.

:: Tu dong mo trinh duyet web truy cap trang chu he thong
start "" "http://localhost:5000"

python app.py

pause
