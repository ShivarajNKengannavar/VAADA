@echo off
set "PATH=%~dp0tools\git\cmd;%PATH%"
"%~dp0tools\gh\bin\gh.exe" auth login --hostname github.com --git-protocol https --web
pause
