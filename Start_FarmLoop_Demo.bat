@echo off
rem Farm Loop H0 - one-click local demo launcher (PC browser preview + LAN phone).
rem Requires: Python, local PostgreSQL on 127.0.0.1:55432, .env.local (copy .env.local.example).
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set "PY=D:\python_file\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" scripts\run_local_demo.py %*
if errorlevel 1 pause
endlocal
