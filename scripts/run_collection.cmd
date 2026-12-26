@echo off
"%~dp0..\.venv\Scripts\python.exe" "%~dp0..\dh.py" collect
exit /b %errorlevel%
