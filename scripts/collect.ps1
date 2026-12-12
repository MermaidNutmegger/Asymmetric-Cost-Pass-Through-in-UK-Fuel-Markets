param([switch]$ArchiveOnly)
# Local Windows runner. Keep browser temporary files out of Git.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if ($ArchiveOnly) {
    $env:PYTHONPATH = "$PWD/src"
    & .venv/Scripts/python.exe -m rf.fallback
    if ($LASTEXITCODE) { throw 'Private archive verification failed.' }
    exit 0
}
# Prefer a project-local Windows distribution when present, otherwise use PATH.
$portable = Join-Path $PWD '.venv-cache/node-v24.22.3-win-x64'
if (Test-Path "$portable/node.exe") { $env:PATH = "$portable;$env:PATH" }
if ((& node --version) -ne 'v24.22.3') { throw 'Install Node 24.22.3. See docs/COLLECTION.md.' }
if (!(Test-Path 'node_modules/playwright/package.json')) { throw 'Run npm ci --ignore-scripts first.' }
$env:PYTHONPATH = "$PWD/src"
$env:TEMP = (New-Item -Force -ItemType Directory .venv-cache).FullName
$env:TMP = $env:TEMP
$env:PYTHONIOENCODING = 'utf-8'
& .venv/Scripts/python.exe -m rf.collector
if ($LASTEXITCODE) { throw 'Fuel Finder collection failed. Check the portal, runner and rejected snapshots.' }
