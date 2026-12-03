@echo off
cd /d "%~dp0engine\examples\research"
if not exist .venv\Scripts\python.exe (
 py -3 -m venv .venv
 if errorlevel 1 goto fail
)
if not exist .venv\installed-v02 (
 .venv\Scripts\python.exe -m pip install -r requirements.txt
 if errorlevel 1 goto fail
 echo installed>.venv\installed-v02
)
if defined WINNIE_BROWSER goto launch
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" goto launch
if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" goto launch
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" goto launch
if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" goto launch
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 echo Browser install failed. Historical reports still work.
:launch
.venv\Scripts\python.exe ..\serve_release.py
:fail
pause
