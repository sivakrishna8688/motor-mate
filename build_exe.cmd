@echo off
rem Builds "Motor Mate.exe" so the app runs on Windows PCs that do not have Python.
rem Run this once, on any Windows PC that has Python 3.10 or newer (double-click it).
rem Result: dist\Motor Mate\ (the program folder) and Motor_Mate_Windows.zip (the same folder, zipped to share).
setlocal
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python 3.10 or newer is needed to BUILD the program ^(not to run it^). Install it from python.org and try again.
  goto failed
)

echo [1/4] Setting up a clean build environment...
if not exist ".venv-build\Scripts\python.exe" %PY% -m venv ".venv-build" || goto failed
".venv-build\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ needed'" || goto failed
".venv-build\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv-build\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller || goto failed

echo [2/4] Building Motor Mate.exe (takes a few minutes)...
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\motor_mate.spec || goto failed

echo [3/4] Adding the settings file and notes...
copy /y config.py "dist\Motor Mate\config.py" >nul || goto failed
copy /y packaging\HOW_TO_RUN.txt "dist\Motor Mate\HOW_TO_RUN.txt" >nul

echo [4/4] Zipping the program folder...
if exist Motor_Mate_Windows.zip del Motor_Mate_Windows.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Motor Mate' -DestinationPath 'Motor_Mate_Windows.zip'" || goto failed

echo.
echo Done.
echo   Program folder: %CD%\dist\Motor Mate\   (double-click "Motor Mate.exe")
echo   To share:       %CD%\Motor_Mate_Windows.zip
pause
exit /b 0

:failed
echo.
echo The build stopped. Check the message above.
pause
exit /b 1
