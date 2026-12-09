@echo off
setlocal
cd /d "%~dp0"
set "clip=data\clip4.mp4"
if exist "%clip%" goto run
set "clip=data\indah kembara\VID20261207124712.mp4"
if exist "%clip%" goto run
echo Drag VID20261207124712.mp4 into this window and press Enter.
set /p "clip=Video: "
set "clip=%clip:"=%"
:run
".venv\Scripts\python.exe" lot_status.py --video "%clip%"
pause
