@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements-vector.txt || goto fail
".venv\Scripts\python.exe" download_model.py || goto fail
".venv\Scripts\python.exe" -X utf8 retrieval.py || goto fail
".venv\Scripts\python.exe" -X utf8 evaluate.py || goto fail
echo BGE and FAISS ready.
pause
exit /b 0
:fail
echo Vector setup failed. Local text retrieval remains available.
pause
exit /b 1
