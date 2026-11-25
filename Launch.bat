@echo off
setlocal
cd /d "%~dp0"

:: 1. Check local virtual environment (.venv or venv)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" main.py
    exit /b
)
if exist "%~dp0.venv\Scripts\python.exe" (
    start "" "%~dp0.venv\Scripts\python.exe" main.py
    exit /b
)
if exist "%~dp0venv\Scripts\pythonw.exe" (
    start "" "%~dp0venv\Scripts\pythonw.exe" main.py
    exit /b
)
if exist "%~dp0venv\Scripts\python.exe" (
    start "" "%~dp0venv\Scripts\python.exe" main.py
    exit /b
)

:: 2. Check system pyw / py launcher
where pyw >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" pyw main.py
    exit /b
)
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" py main.py
    exit /b
)

:: 3. Check system pythonw / python
where pythonw >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" pythonw main.py
    exit /b
)
where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" python main.py
    exit /b
)

echo [ERROR] Python was not found on your system!
echo Please make sure Python 3.10+ is installed and added to PATH.
pause
