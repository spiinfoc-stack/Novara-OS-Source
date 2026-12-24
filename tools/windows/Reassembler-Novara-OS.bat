@echo off
rem Lance le script PowerShell de reassemblage de l'ISO Novara OS (sans droits administrateur).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Reassembler-Novara-OS.ps1"
echo.
pause
