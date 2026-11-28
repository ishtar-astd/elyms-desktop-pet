@echo off
setlocal
pushd "%~dp0"
if errorlevel 1 goto failed

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
    if not errorlevel 1 goto install
)
where py.exe >nul 2>nul
if errorlevel 1 goto use_python
py -3 -m venv ".venv"
if not errorlevel 1 goto install

:use_python
where python.exe >nul 2>nul
if errorlevel 1 goto use_conda
python -m venv ".venv"
if not errorlevel 1 goto install

:use_conda
if not defined CONDA_PYTHON_EXE goto failed
if not exist "%CONDA_PYTHON_EXE%" goto failed
"%CONDA_PYTHON_EXE%" -m venv ".venv"
if errorlevel 1 goto failed

:install
".venv\Scripts\python.exe" -c "from PyQt5.QtWidgets import QApplication; from win32ctypes.pywin32 import win32cred" >nul 2>nul
if not errorlevel 1 goto launch
echo Installing desktop pet dependencies...
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failed

:launch
set "PYTHONPATH=%CD%\src"
start "" ".venv\Scripts\pythonw.exe" -m elyms_desktop_pet
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo.
echo Could not start. Check the error above and confirm Python and internet access are available.
pause
exit /b 1
