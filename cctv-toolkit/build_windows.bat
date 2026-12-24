@echo off
setlocal
cd /d "%~dp0"

py -3 --version >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")

%PY% -m venv .venv
if errorlevel 1 exit /b 1
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt "pyinstaller>=6.0"
if errorlevel 1 exit /b 1

pyinstaller --noconfirm --clean cctv-toolkit.spec
if errorlevel 1 exit /b 1

echo.
echo Build complete: dist\CCTV-Toolkit.exe
