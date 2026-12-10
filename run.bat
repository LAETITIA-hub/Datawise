@echo off
cd /d "%~dp0"
set "PY=py"
where py >nul 2>&1 || set "PY=python"
if not exist .venv\Scripts\python.exe (
  %PY% -3 -m venv .venv
  if errorlevel 1 %PY% -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
.venv\Scripts\python.exe app.py
