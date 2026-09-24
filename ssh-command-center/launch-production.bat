@echo off
setlocal

set "APP_DIR=%~dp0"
set "PROD_VENV=C:\BulkSSH"
set "PYTHON_EXE=%PROD_VENV%\Scripts\python.exe"
set "PYTHONW_EXE=%PROD_VENV%\Scripts\pythonw.exe"

if not exist "%PYTHON_EXE%" goto :missing_venv
if not exist "%PYTHONW_EXE%" goto :missing_venv

cd /d "%APP_DIR%"

"%PYTHON_EXE%" -c "import netmiko, xlsxwriter, tkinter" >nul 2>&1
if errorlevel 1 goto :missing_dependency

rem Run directly from the copied source. No pip, build isolation, or network is used.
set "PYTHONPATH=%APP_DIR%src"
"%PYTHON_EXE%" -c "import ssh_command_center" >nul 2>&1
if errorlevel 1 goto :app_failed

start "SSH Command Center" "%PYTHONW_EXE%" -m ssh_command_center
exit /b 0

:missing_venv
echo.
echo Production Python was not found at:
echo   %PYTHON_EXE%
echo.
echo Confirm that C:\BulkSSH is the virtual-environment root and contains
echo Scripts\python.exe and Scripts\pythonw.exe.
goto :failure

:missing_dependency
echo.
echo The production virtual environment is missing one or more required libraries.
echo Run this command from an Administrator-approved terminal if package installation is allowed:
echo.
echo   "%PYTHON_EXE%" -m pip install netmiko xlsxwriter
goto :failure

:app_failed
echo.
echo SSH Command Center could not be loaded from:
echo   %APP_DIR%src
echo.
echo Confirm that the complete deployment directory was copied, including src.
goto :failure

:failure
echo.
pause
exit /b 1

