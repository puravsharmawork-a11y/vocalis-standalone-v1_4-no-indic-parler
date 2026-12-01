@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Please run setup.bat first.
  pause & exit /b 1
)
call .venv\Scripts\activate.bat
echo Installing build tools...
pip install pyinstaller pywebview
if errorlevel 1 ( echo Could not install build tools. & pause & exit /b 1 )
echo.
echo Building Vocalis.exe (this takes 5-20 minutes and the folder will be large)...
python build_exe.py --console
echo.
echo Test it:  dist\Vocalis\Vocalis.exe
echo When it works, build the final no-black-window version with:  python build_exe.py
pause
