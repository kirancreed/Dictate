@echo off
REM Double-click to start dictation, or run from CMD with extra flags, e.g.  dictate.bat --mode hold
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m dictate %*
) else (
  python -m dictate %*
)
