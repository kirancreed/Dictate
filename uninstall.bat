@echo off
setlocal
REM Removes Dictate from this PC. Also runs from Settings > Apps > Installed apps > Dictate > Uninstall.
REM It closes Dictate, removes the shortcuts, start with Windows, the Installed apps entry, the
REM downloaded speech and AI models (and Ollama, if Dictate installed it) and Dictate's settings,
REM then deletes this folder.
cd /d "%~dp0"
set "DIR=%~dp0"
if "%DIR:~-1%"=="\" set "DIR=%DIR:~0,-1%"
title Uninstall Dictate
echo.
echo  ==============================================
echo    Uninstall Dictate
echo  ==============================================
echo.
echo  This removes Dictate from this PC: the app and its settings, the shortcuts,
echo  start with Windows, and the downloaded speech and AI models.
echo.
choice /c YN /m "Remove Dictate now"
if errorlevel 2 exit /b 0
echo.

REM Safety: only delete a folder that really is Dictate's.
if not exist "%DIR%\dictate\__init__.py" goto :notdictate
if not exist "%DIR%\install.bat" goto :notdictate

echo [1/3] Closing Dictate and removing shortcuts, the Installed apps entry and the models...
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m dictate --uninstall
) else (
  del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Dictate.lnk" 2>nul
  del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Dictate.lnk" 2>nul
  del "%USERPROFILE%\Desktop\Dictate.lnk" 2>nul
  reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\Dictate" /f >nul 2>&1
  if exist "%LOCALAPPDATA%\dictate" rmdir /s /q "%LOCALAPPDATA%\dictate"
)
REM In case the step above couldn't run, make sure the Installed apps entry is gone.
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\Dictate" /f >nul 2>&1

echo [2/3] Deleting the Dictate folder...
echo [3/3] Done. Dictate has been removed.
echo.
pause
REM Leave the folder first, then delete it (this file included) as the very last step.
cd /d "%TEMP%"
(goto) 2>nul & rmdir /s /q "%DIR%"
exit /b 0

:notdictate
echo  This doesn't look like a Dictate folder, so nothing was deleted.
pause
exit /b 1
