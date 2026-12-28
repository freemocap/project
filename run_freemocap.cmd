@echo off
rem Double-click: launches FreeMoCap server and UI from repos\freemocap.
set "target=%~dp0repos\freemocap\run_freemocap.cmd"
if not exist "%target%" (
    echo Missing %target%. Run "poe setup" first.
    pause
    exit /b 1
)
call "%target%" %*
