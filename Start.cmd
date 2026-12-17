@echo off
if not exist "%~dp0work\desk2\Scripts\pythonw.exe" goto setup
if not exist "%~dp0work\asr\short.onnx" goto setup
start "" "%~dp0work\desk2\Scripts\pythonw.exe" "%~dp0app\pilot.py"
exit /b
:setup
call "%~dp0Setup.cmd"
