@echo off
cd /d "%~dp0"
title Inlink - Campus Social Network

set PYTHON_BIN="%LOCALAPPDATA%\Python\bin\pythonw.exe"
set PYTHON_CLI="%LOCALAPPDATA%\Python\bin\python.exe"

if exist %PYTHON_BIN% (
    start "" %PYTHON_BIN% "inlink.py"
) else if exist %PYTHON_CLI% (
    start "" %PYTHON_CLI% "inlink.py"
) else (
    start "" python "inlink.py"
)
exit
