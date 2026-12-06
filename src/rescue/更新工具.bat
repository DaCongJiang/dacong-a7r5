@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在关闭旧版本…
taskkill /IM A7R5Rescue.exe /F >nul 2>&1
timeout /t 2 >nul
echo 复制新版本…
xcopy /E /Y /I "dist\A7R5Rescue\*" "." >nul
rd /S /Q "dist" >nul 2>&1
echo 完成。双击 A7R5Rescue.exe 启动新版本。
pause
