@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
start "" "%USERPROFILE%\.venvs\kho_kiem_dinh\Scripts\pythonw.exe" app\dashboard.py
