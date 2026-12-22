@echo off
rem Double-click this on Windows.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo First run: setting up. This takes a minute or two.
  py -3 -m venv .venv || python -m venv .venv || goto :nopython
)
.venv\Scripts\python -m pip install -q -r requirements.txt || goto :failed
if not exist .env copy .env.example .env >nul
.venv\Scripts\python -m streamlit run app.py
goto :eof
:nopython
echo Python 3.11 or newer is needed. Get it at https://www.python.org/downloads/
:failed
pause
