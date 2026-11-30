@echo off
setlocal
REM ================================================================
REM  Create a desktop shortcut "Proteus" -> start.bat (v0.9)
REM  Run once; afterwards double-click the desktop icon to start.
REM ================================================================

set "ROOT=%~dp0"
set "TARGET=%ROOT%start.bat"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut((Join-Path $d 'Proteus.lnk')); $s.TargetPath='%TARGET%'; $s.WorkingDirectory='%ROOT%'; $s.IconLocation='%ROOT%assets\brand\proteus.ico'; $s.Description='Proteus one-click launcher'; $s.Save()"

if errorlevel 1 (
    echo [ERROR] Failed to create the desktop shortcut.
    pause
    exit /b 1
)

echo Done. Desktop shortcut "Proteus" created.
pause
