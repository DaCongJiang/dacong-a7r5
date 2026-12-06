@echo off
chcp 65001 >nul
cd /d "%~dp0"
"A7R5Rescue.exe"
if errorlevel 1 pause
