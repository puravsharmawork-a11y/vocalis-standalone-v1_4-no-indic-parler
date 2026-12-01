@echo off
rem ============================================================
rem  make_setup.bat  -  ONE double-click that builds Vocalis-Setup.exe
rem  Run it on a Windows PC that has Python 3.12 (tick "Add to PATH").
rem  Result: installer\Output\Vocalis-Setup.exe
rem  Options (type after the name):  lean  = skip natural voices (small, fast test build)
rem                                   nomodels = small installer: the program parts go in, the voice models do NOT. Users download
rem                                           the voices and languages they want inside the app (Voice packs tab)
rem ============================================================
setlocal
cd /d "%~dp0"
set LEAN=0
set NOMODELS=0
set MODELARG=
for %%A in (%*) do (
  if /i "%%A"=="lean" set LEAN=1
  if /i "%%A"=="nomodels" set NOMODELS=1
)
if "%NOMODELS%"=="1" set MODELARG=--no-models

echo.
echo [1/6] Checking Python...
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.12 from https://www.python.org/downloads/ and tick "Add python.exe to PATH". Then run this again.
  pause & exit /b 1
)

echo.
echo [2/6] Private environment + core program...
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller pywebview
if errorlevel 1 ( echo Core install failed. Check your internet. & pause & exit /b 1 )

echo.
echo [3/6] Voices to put inside the app...
if "%LEAN%"=="1" (
  echo Lean build: no natural voices inside the installer.
) else (
  pip install -r requirements-voices.txt
  pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
  if "%NOMODELS%"=="0" python -m vocalis download-models
  pip install -r requirements-translate.txt
  if "%NOMODELS%"=="0" python -m vocalis download-translation --langs hi,bn
)

echo.
echo [4/6] Building the app folder (5-20 minutes)...
python build_exe.py --console %MODELARG%
if errorlevel 1 ( echo Build failed. Read the red text above. & pause & exit /b 1 )

echo.
echo [5/6] Testing the built app (must say RESULT: PASS)...
dist\Vocalis\Vocalis.exe selftest
if errorlevel 1 ( echo Self-test of the built app FAILED. Stop here and send the text above to the developer. & pause & exit /b 1 )
python build_exe.py --keep-cache %MODELARG%
if errorlevel 1 ( echo Final build failed. & pause & exit /b 1 )

echo.
echo [6/6] Making Vocalis-Setup.exe...
set ISCC=
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set ISCC=%%~P
if not defined ISCC (
  echo Inno Setup is not installed. Installing it now with winget ^(free^)...
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
  for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set ISCC=%%~P
)
if not defined ISCC (
  echo Could not find or install Inno Setup. Install it from https://jrsoftware.org/isdl.php and run this file again.
  pause & exit /b 1
)
"%ISCC%" installer\vocalis.iss
if errorlevel 1 ( echo Installer build failed. & pause & exit /b 1 )

echo.
echo ============================================================
echo  DONE.  Your installer:  %~dp0installer\Output\Vocalis-Setup.exe
echo  Double-click it on any Windows PC to install Vocalis (no Python needed there).
echo ============================================================
explorer installer\Output
pause
