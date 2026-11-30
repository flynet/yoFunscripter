@echo off
rem Start yoFunscripter from the source checkout (development run).
rem
rem   run.bat
rem
rem The virtual environment is created on the first run. The release build is a
rem packaged exe (build.ps1): this script is for working on the code.
rem
rem The app uses only the bundled ffmpeg/ffprobe and never the ffmpeg of PATH: a source
rem checkout resolves bin\ of the repository, which tools\fetch_ffmpeg.ps1 fills with
rem the static build.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo Creating the virtual environment...
    uv sync
    if errorlevel 1 goto :error
)

if not exist "bin\ffmpeg.exe" goto :need_ffmpeg
if not exist "bin\ffprobe.exe" goto :need_ffmpeg
goto :run

:need_ffmpeg
if exist "tools\ffmpeg\ffmpeg.exe" if exist "tools\ffmpeg\ffprobe.exe" goto :copy_ffmpeg
echo Downloading the static ffmpeg and ffprobe...
powershell -ExecutionPolicy Bypass -File "tools\fetch_ffmpeg.ps1"
if errorlevel 1 goto :error
goto :run

:copy_ffmpeg
rem tools\ffmpeg is the source of the build: a checkout copies it to bin\ (80 MB
rem download is needed only when tools\ffmpeg is empty)
echo Copying the static ffmpeg and ffprobe to bin\ ...
if not exist "bin" mkdir "bin"
copy /y "tools\ffmpeg\ffmpeg.exe" "bin\" >nul
copy /y "tools\ffmpeg\ffprobe.exe" "bin\" >nul
if not exist "bin\ffprobe.exe" goto :error
goto :run

:run
rem src is on the path so a checkout runs even when the project is not installed.
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
start "yoFunscripter" ".venv\Scripts\pythonw.exe" -m yofunscripter
exit /b 0

:error
echo.
echo Could not prepare the development run. Install uv (https://docs.astral.sh/uv/),
echo run "uv sync" in this folder, and check that tools\fetch_ffmpeg.ps1 can download
echo the ffmpeg build.
pause
exit /b 1
