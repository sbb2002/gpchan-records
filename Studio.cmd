@echo off
cd /d "%~dp0"
python webstudio.py --open
if errorlevel 1 pause
