@echo off
rem Farm Loop H0 - local demo using the real AGRI_SYNC ESP32 on USB serial (COM3).
rem The bridge reads schema-1 JSON from the ESP32 serial CLI, publishes it to the
rem local MQTT broker and forwards app commands (firmware safety rules apply).
rem Requires the ESP32 USB cable connected (CP210x COM port) and .env.local.
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set "PY=D:\python_file\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" scripts\run_local_demo.py --reset --device-source esp32 --esp32-port COM3 %*
if errorlevel 1 pause
endlocal
