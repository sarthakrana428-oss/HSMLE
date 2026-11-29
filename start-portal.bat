@echo off
title HSMLE B2B Portal Launcher
cd /d "%~dp0"
echo Starting HSMLE Backend and Frontend Servers...
python run_servers.py
pause
