@echo off
chcp 65001 >nul
setlocal
set PY=D:\A7R5\build\engine\python\python.exe
set PYTHONPATH=D:\A7R5\_pysite;D:\A7R5\_deps;%~dp0
set PYTHONUTF8=1
if "%~1"=="" (
  echo 用法: rescue.bat ^<命令^> [参数]
  "%~dp0A7R5Rescue.exe" --help
  pause
  exit /b 0
)
"%~dp0A7R5Rescue.exe" %*
echo.
pause
