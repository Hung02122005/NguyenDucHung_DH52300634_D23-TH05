@echo off
rem Mo app giao dien Pipeline dbt (Nhom 18). Bam dup file nay.
cd /d "%~dp0"
set PYTHONUTF8=1
start "" "%USERPROFILE%\.venvs\kho_kiem_dinh\Scripts\pythonw.exe" app\app_kho.py
