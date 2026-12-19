@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3 plotline.py %*
goto done
:usepython
python plotline.py %*
:done
if errorlevel 1 pause
endlocal
