@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set OMP_NUM_THREADS=2
cd /d "%~dp0"
".venv\Scripts\python.exe" -m ml.train %*
exit /b %errorlevel%
