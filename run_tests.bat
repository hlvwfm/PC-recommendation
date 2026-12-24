@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pytest -q || exit /b 1
call npm.cmd --prefix frontend test || exit /b 1
call npm.cmd --prefix frontend run build || exit /b 1
if /I "%~1"=="--e2e" (
  ".venv\Scripts\python.exe" tests\e2e\browser_check.py || exit /b 1
)
exit /b 0
