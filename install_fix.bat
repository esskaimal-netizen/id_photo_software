@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat

echo FORCE INSTALLING compatible onnxruntime for Python 3.14...
echo -------------------------------------------------------------
pip uninstall -y onnxruntime onnxruntime-gpu rembg

echo Installing nightly/pre-release onnxruntime...
pip install --pre --upgrade --force-reinstall onnxruntime
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: Could not install onnxruntime.
    echo Please try installing Python 3.11 or 3.12 instead.
    pause
    exit /b
)

echo Installing rembg...
pip install --pre --upgrade rembg[cpu]

echo.
echo Installation complete. Verifying...
python -c "import onnxruntime; print(f'Success! ORT Version: {onnxruntime.__version__}')"

pause
