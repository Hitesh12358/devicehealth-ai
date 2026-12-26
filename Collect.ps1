[CmdletBinding()]
param([string]$OutputDirectory = (Join-Path $env:LOCALAPPDATA 'DeviceHealthAI\inbox'))
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'dh.py') collect --folder $OutputDirectory
if ($LASTEXITCODE) { throw 'Collection failed. Check dh.py summary and troubleshooting.' }
