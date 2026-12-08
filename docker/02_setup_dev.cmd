@echo off
rem double-click launcher of setup\02_setup_dev.ps1: windows opens a .ps1 in an editor on a double click
rem - asks first: y runs the script, n closes the window without doing anything
rem - %~dp0: the folder of this file, with its trailing backslash
rem - pause: the window stays open at the end, so its output can be read
choice /c yn /m "DEV: build the images, start the dev stack and run setup_warehouse. never during a load"
if errorlevel 2 exit /b
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\02_setup_dev.ps1"
pause
