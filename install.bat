@echo off
setlocal EnableDelayedExpansion
REM One-click installer for Dictate. Double-click this file.
REM It can be run again at any time: it only adds what is missing, and keeps your config.toml.
cd /d "%~dp0"
title Dictate installer
echo.
echo  ==============================================
echo    Dictate Setup
echo  ==============================================
echo.

REM ---- 1. Find Python 3.11 to 3.14 ----------------------------------------------
REM The speech parts (faster-whisper and friends) don't have downloads for brand-new Python
REM versions yet, so a supported version is picked even if a newer one is installed.
set "PY="
for %%V in (3.13 3.12 3.11 3.14) do (
  if not defined PY py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 14) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  for %%V in (313 312 311) do (
    if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe""
  )
)
if not defined PY (
  echo [1/7] Python 3.11 to 3.14 is required but was not found.
  where winget >nul 2>&1
  if errorlevel 1 (
    echo       Install Python 3.13 from https://www.python.org/downloads/
    echo       select "Add python.exe to PATH", then run install.bat again.
    pause
    exit /b 1
  )
  choice /c YN /m "      Install Python 3.13 now (free, from Microsoft's winget)"
  if errorlevel 2 exit /b 1
  winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
  if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe""
  if not defined PY (
    echo       Python is installed. Close this window and run install.bat again.
    pause
    exit /b 1
  )
)
%PY% -c "import sys; print('[1/7] Using Python', sys.version.split()[0])"

REM ---- 2. Private folder for the tool's parts -----------------------------------
REM If an earlier run made it with an unsupported Python, make it again.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 14) else 1)" >nul 2>&1
  if errorlevel 1 (
    echo [2/7] Rebuilding the Python environment for a supported Python version...
    rmdir /s /q .venv
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo [2/7] Creating Dictate's Python environment ^(.venv^)...
  %PY% -m venv .venv > "%TEMP%\dictate-step.log" 2>&1 || (set "STEP=venv" & goto :failed)
) else (
  echo [2/7] Python environment found.
)
set "VPY=.venv\Scripts\python.exe"
REM If Dictate is running (installing again, or updating), close it so its files can be replaced.
"%VPY%" -m dictate --quit >nul 2>&1

REM ---- 3. Install the parts ------------------------------------------------------
echo [3/7] Installing components ^(this takes a few minutes the first time^)...
"%VPY%" -m pip install --upgrade pip --quiet --disable-pip-version-check > "%TEMP%\dictate-step.log" 2>&1
"%VPY%" -m pip install -r requirements.txt --disable-pip-version-check --progress-bar off > "%TEMP%\dictate-step.log" 2>&1 || (set "STEP=parts" & goto :failed)
echo       Done.

REM ---- 4. Settings file -----------------------------------------------------------
if not exist "config.toml" (
  copy /y config.example.toml config.toml >nul
  echo [4/7] Created config.toml with the default settings.
) else (
  echo [4/7] Keeping your existing settings ^(config.toml^).
)

REM ---- 5. Speech model -------------------------------------------------------------
echo [5/7] Downloading the speech model ^(about 630 MB, one time^)...
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
"%VPY%" -m dictate --download-model || (set "STEP=model" & type nul > "%TEMP%\dictate-step.log" & goto :failed)

REM ---- 6. AI clean-up: Ollama and its model ---------------------------------------
echo [6/7] Setting up AI clean-up ^(Ollama and the Gemma 4 model, one time^)...
set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not exist "!OLLAMA!" for /f "delims=" %%O in ('where ollama 2^>nul') do if not exist "!OLLAMA!" set "OLLAMA=%%O"
:ollama_install
if exist "!OLLAMA!" goto :ollama_ready
echo       Installing Ollama ^(free^)...
set "OLLAMA_BY_DICTATE=1"
where winget >nul 2>&1
if not errorlevel 1 winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements > "%TEMP%\dictate-step.log" 2>&1
if exist "!OLLAMA!" goto :ollama_ready
curl -L --fail --silent --show-error -o "%TEMP%\OllamaSetup.exe" https://ollama.com/download/OllamaSetup.exe > "%TEMP%\dictate-step.log" 2>&1
if exist "%TEMP%\OllamaSetup.exe" start "" /wait "%TEMP%\OllamaSetup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
del "%TEMP%\OllamaSetup.exe" >nul 2>&1
if exist "!OLLAMA!" goto :ollama_ready
echo       Ollama couldn't be installed.
choice /c YN /m "      Try again"
if errorlevel 2 (set "STEP=ai" & goto :failed)
goto :ollama_install
:ollama_ready
REM Remember that Dictate installed Ollama, so uninstall.bat removes it again.
if defined OLLAMA_BY_DICTATE (
  if not exist "%LOCALAPPDATA%\dictate" mkdir "%LOCALAPPDATA%\dictate"
  type nul > "%LOCALAPPDATA%\dictate\ollama-installed-by-dictate"
)
:ai_model
"%VPY%" -m dictate --setup-ai && goto :ai_done
choice /c YN /m "      Try the download again"
if errorlevel 2 (set "STEP=ai" & type nul > "%TEMP%\dictate-step.log" & goto :failed)
goto :ai_model
:ai_done

REM ---- 7. Shortcuts ----------------------------------------------------------------
echo [7/7] Adding Dictate to the Start menu and desktop...
"%VPY%" -m dictate --install-shortcuts
echo.
choice /c YN /m "Start Dictate by itself every time Windows starts"
if errorlevel 2 (
  "%VPY%" -m dictate --startup off >nul
) else (
  "%VPY%" -m dictate --startup on
)

echo.
echo  Setup complete.
echo.
start "" ".venv\Scripts\pythonw.exe" -m dictate
pause
exit /b 0

:failed
echo.
echo  ==============================================
echo    Setup stopped at the step above.
echo  ==============================================
%PY% setup\explain.py %STEP% "%TEMP%\dictate-step.log"
echo.
pause
exit /b 1
