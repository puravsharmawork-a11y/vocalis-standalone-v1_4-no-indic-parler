@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo   Vocalis setup (Windows)
echo ==========================================
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python was not found. Install Python 3.11 or 3.12 from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add python.exe to PATH" on the first installer screen. Then run setup.bat again.
  pause
  exit /b 1
)
if not exist .venv (
  echo Creating a private Python environment...
  python -m venv .venv
  if errorlevel 1 ( echo Could not create the environment. & pause & exit /b 1 )
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
echo.
echo Installing the core program...
pip install -r requirements.txt
if errorlevel 1 ( echo Core install failed. Check your internet connection. & pause & exit /b 1 )
echo.
set /p VOICES="Install the natural voices (Kokoro, big download ~1-2 GB)? [Y/n]: "
if /i not "%VOICES%"=="n" (
  pip install -r requirements-voices.txt
  if errorlevel 1 ( echo. & echo Natural voices failed to install. The app still works with basic voices. See README section Troubleshooting. )
  pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
  python -m vocalis download-models
)
echo.
echo Indian English and Indian-language voices (svara-TTS) are big: about 7 GB, and need a good NVIDIA GPU to be fast.
set /p INDIAN="Install Indian voices (Indian English accent, Hindi, Tamil, Telugu, Bengali...)? [y/N]: "
if /i "%INDIAN%"=="y" (
  pip install -r requirements-indic.txt
  python -m vocalis download-models --indian
)
echo.
set /p TRANS="Install translation (so English text can be spoken in Hindi, Bengali, etc.)? [Y/n]: "
if /i not "%TRANS%"=="n" (
  pip install -r requirements-translate.txt
  python -m vocalis download-translation --langs hi,bn
)
echo.
echo Running a quick self-test...
python -m vocalis selftest
echo.
echo Creating a Desktop shortcut...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Vocalis.lnk'); $s.TargetPath='%~dp0run.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()" 2>nul
echo.
echo Done. Double-click run.bat (or the Vocalis icon on your Desktop) to start.
pause
