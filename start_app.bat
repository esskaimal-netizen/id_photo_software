@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat

echo Starting application...
python main.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Application crashed! See error above.
    pause
)
pause
