@echo off
cd /d "%~dp0"
if exist env\python.exe goto run

set "CONDA=%USERPROFILE%\miniconda3\condabin\conda.bat"
if exist "%CONDA%" goto create

choice /m "Miniconda is not installed. Download and install it for the current user"
if errorlevel 2 exit /b 1
curl -L -o "%TEMP%\miniconda.exe" https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe
if errorlevel 1 exit /b 1
start /wait "" "%TEMP%\miniconda.exe" /InstallationType=JustMe /RegisterPython=0 /S /D=%USERPROFILE%\miniconda3
del "%TEMP%\miniconda.exe"
if not exist "%CONDA%" (
    echo Miniconda installation failed.
    pause
    exit /b 1
)

:create
choice /m "Create the app's Python environment in env\ (downloads packages)"
if errorlevel 2 exit /b 1
set CONDA_DEFAULT_CHANNELS=conda-forge
call "%CONDA%" env create -p env -f environment.yml
if errorlevel 1 (
    pause
    exit /b 1
)

:run
start "" env\pythonw.exe app.py
