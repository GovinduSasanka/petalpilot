@echo off
py -3.11 "%~dp0app\setup.py"
if errorlevel 1 pause
