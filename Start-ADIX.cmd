@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
set "ADIX_EXIT_CODE=%ERRORLEVEL%"
if not "%ADIX_EXIT_CODE%"=="0" pause
exit /b %ADIX_EXIT_CODE%
