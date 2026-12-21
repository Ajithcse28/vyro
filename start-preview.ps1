$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path 'instance/preview.db')) { throw 'Missing VYRO preview database' }
$env:DATABASE_URL = 'sqlite:///preview.db'
& .\.preview\Scripts\python.exe -m flask --app wsgi run --no-debugger --no-reload --port 5055
