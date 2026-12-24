@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
py -3.11 --version || goto :fail
node --version || goto :fail
call npm.cmd --version || goto :fail
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv || goto :fail
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if errorlevel 1 ".venv\Scripts\python.exe" -m ensurepip || goto :fail
if exist requirements.lock.txt (
  ".venv\Scripts\python.exe" -m pip install -r requirements.lock.txt || goto :fail
) else (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
)
call npm.cmd --prefix frontend ci --no-audit --no-fund || goto :fail
rem Tạo .env trước, vì cấu hình được đọc ngay khi bootstrap khởi động.
".venv\Scripts\python.exe" -m scripts.bootstrap --env-only || goto :fail
".venv\Scripts\python.exe" -m scripts.bootstrap || goto :fail
echo Sẵn sàng. Chạy start.bat để mở ứng dụng.
exit /b 0
:fail
echo Cài đặt gặp lỗi. Kiểm tra Python 3.11, Node.js và dịch vụ MySQL theo docs\INSTALLATION_GUIDE.md.
exit /b 1
