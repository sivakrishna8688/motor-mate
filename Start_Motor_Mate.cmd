@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto pythonpath
py -3 -m venv ".venv"
if errorlevel 1 goto failed
goto deps
:pythonpath
python -m venv ".venv"
if errorlevel 1 goto failed
:deps
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,10)"
if errorlevel 1 goto failed
fc /b requirements.txt ".venv\motor_mate_requirements.txt" >nul 2>nul
if not errorlevel 1 goto launch
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt ".venv\motor_mate_requirements.txt" >nul
:launch
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost --server.headless false --browser.serverAddress localhost
if errorlevel 1 goto failed
exit /b 0
:failed
echo Motor Mate could not start. Check the message above. Use Python 3.10 or newer and an internet connection for the first setup. MySQL must be running, with your password set in config.py.
pause
exit /b 1
