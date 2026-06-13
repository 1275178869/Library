@echo off
title Library Seat System

echo ==================================================
echo   Library Seat System  /  图书馆座位识别系统
echo ==================================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.11+
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist "venv\" (
    echo [INFO] First run - creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create venv
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

echo [INFO] Installing / checking dependencies...
pip install -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] pip install failed
    pause
    exit /b 1
)

echo.
echo [OK] Starting server...
echo.
echo   Student  :  http://localhost:8000/
echo   Admin    :  http://localhost:8000/admin
echo   API Docs :  http://localhost:8000/docs
echo.
echo   Press Ctrl+C to stop
echo ==================================================
echo.

cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

pause
