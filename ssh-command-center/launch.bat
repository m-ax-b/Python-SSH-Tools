@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo First run: creating the local environment...
    py -3 -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install --upgrade pip || goto :error
    ".venv\Scripts\python.exe" -m pip install -e . || goto :error
)
".venv\Scripts\pythonw.exe" -m ssh_command_center
exit /b 0

:error
echo.
echo Setup failed. Confirm Python 3.10 or newer is installed, then try again.
pause
exit /b 1

