@echo off
rem double-click launcher of setup\01_setup_env.ps1: windows opens a .ps1 in an editor on a double click
rem - asks first: y runs the script, n closes the window without doing anything
rem - %~dp0: the folder of this file, with its trailing backslash
rem - pause: the window stays open at the end, so its output can be read
choice /c yn /m "create the env files docker\.env (dev) and docker\.env.prod (prod)"
if errorlevel 2 exit /b
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\01_setup_env.ps1"
pause
