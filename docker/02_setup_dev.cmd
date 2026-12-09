@echo off
rem double-click launcher of setup\02_setup_dev.ps1: windows opens a .ps1 in an editor on a double click
rem - asks first: y runs the script, n closes the window without doing anything
rem - %~dp0: the folder of this file, with its trailing backslash
rem - pause: the window stays open at the end, so its output can be read
rem - then asks whether to run setup_warehouse: n passes -SkipSetupWarehouse, for a change with no seed or model
rem - errorlevel 2: n, the second of /c yn
setlocal
choice /c yn /m "DEV: build the images and start the dev stack. never during a load"
if errorlevel 2 exit /b
set "skip="
choice /c yn /m "Run setup_warehouse too, every relation built? only needed after a seed or a model changed"
if errorlevel 2 set "skip=-SkipSetupWarehouse"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\02_setup_dev.ps1" %skip%
pause
