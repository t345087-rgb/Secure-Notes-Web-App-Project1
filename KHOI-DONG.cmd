@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto deps
py -3.12 --version >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv .venv || goto error
goto deps

:fallback
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv || goto error

:deps
if exist ".venv\secure-notes-deps.ok" goto init
"%PY%" -m pip install -r requirements-dev.txt || goto error
"%PY%" -m pip check || goto error
echo OK>".venv\secure-notes-deps.ok"

:init
"%PY%" init_env.py || goto error

:menu
echo.
echo ===== SECURE NOTES / PROJECT 1 =====
echo [1] Chay 29 kiem thu tren du lieu tam
echo [2] Tao quan tri vien moi
echo [3] Chay ung dung tren may nay
echo [4] Nhap database.db cu vao CSDL trong - tuy chon, truoc buoc 2
echo [0] Thoat
choice /c 12340 /n /m "Lua chon: "
if errorlevel 5 exit /b 0
if errorlevel 4 goto migrate
if errorlevel 3 goto run
if errorlevel 2 goto admin
if errorlevel 1 goto tests
exit /b 0

:tests
"%PY%" -m pytest -q
goto menu

:admin
"%PY%" -m flask --app app create-admin
goto menu

:migrate
echo Can co ban sao database.db cu cung thu muc voi app.py.
echo Tai khoan cu deu thanh user. File goc khong bi sua.
choice /c YN /n /m "Tiep tuc? Y/N "
if errorlevel 2 goto menu
if not errorlevel 1 goto menu
"%PY%" -m flask --app app import-legacy database.db
goto menu

:run
echo Mo dia chi Flask in ra trong trinh duyet. Dung bang Ctrl+C.
"%PY%" app.py
if errorlevel 1 goto error
exit /b 0

:missing
echo Can cai Python 3.12. Bat Python Launcher hoac them Python vao PATH.
:error
echo Chua chay duoc. Xem thong bao ben tren va README.md.
pause
exit /b 1
