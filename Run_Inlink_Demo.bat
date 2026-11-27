@echo off
cd /d "%~dp0"
title Inlink - Campus Social Network (Demo Mode)

set PYTHON_CLI="%LOCALAPPDATA%\Python\bin\python.exe"

if exist %PYTHON_CLI% (
    %PYTHON_CLI% "inlink.py" --demo
) else (
    python "inlink.py" --demo
)
if errorlevel 1 pause
