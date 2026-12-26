@echo off
setlocal
cd /d "%~dp0"
if not exist dist\index.html goto failed
if exist .git goto existing
git rev-parse --is-inside-work-tree >nul 2>&1
if not errorlevel 1 goto existing
echo This creates a new Git repository and pushes the initial release to:
echo https://github.com/Hitesh12358/devicehealth-ai
echo First create that EMPTY repository in GitHub. Private visibility is recommended.
echo Only use this launcher on the original extracted source.
choice /C YN /M "Prepare the initial local commit"
if errorlevel 2 exit /b 1
git init -b main
if errorlevel 1 goto failed
git add -- .gitignore .gitattributes README.md Collect.ps1 health.py generate.py test_health.py test.cjs requirements.txt Demo.cmd Laptop.cmd Publish.cmd dist/index.html dist/data.js dist/app.js
if errorlevel 1 goto failed
git diff --cached --check
if errorlevel 1 goto failed
git --no-pager diff --cached --stat
git remote add origin https://Hitesh12358@github.com/Hitesh12358/devicehealth-ai.git
if errorlevel 1 goto failed
choice /C YN /M "Commit and push the listed source files to your GitHub account"
if errorlevel 2 exit /b 1
git commit -m "feat: add DeviceHealth AI fleet replay and local Windows health pilot"
if errorlevel 1 goto failed
git push -u origin main
if errorlevel 1 goto failed
git ls-remote origin refs/heads/main
if errorlevel 1 goto failed
echo Push complete.
pause
exit /b 0
:existing
echo Existing Git project detected. No changes made. See README.md.
pause
exit /b 1
:failed
echo Stopped. Review the Git error above. See README.md for recovery.
pause
exit /b 1
