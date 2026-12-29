@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -c "import streamlit; assert streamlit.__version__=='1.69.0'" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
echo Open http://127.0.0.1:8501 in a browser. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless=false --server.port=8501
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, network, and port 8501. See README.md.
pause
exit /b 1
