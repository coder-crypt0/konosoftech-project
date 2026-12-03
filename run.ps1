$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = '.\.venv\Scripts\python.exe'

if (!(Test-Path -LiteralPath $projectPython)) {
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if (!$launcher) { throw 'Install Python 3.12 with the Windows Python launcher, then run this script again.' }
    & $launcher.Source -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 environment. Check that py -3.12 works.' }
    & $projectPython -m pip install -r requirements-lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}

$projectPythonVersion = & $projectPython -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
if ($LASTEXITCODE -ne 0 -or $projectPythonVersion -ne '3.12') {
    throw 'Speech Graph uses Python 3.12. Rename the existing .venv, then run this script to create a new one with py -3.12.'
}
& $projectPython -c 'import en_core_web_sm, fastapi, uvicorn'
if ($LASTEXITCODE -ne 0) {
    throw 'Speech Graph could not import its Python dependencies. Rename the existing .venv and run this script to reinstall from requirements-lock.txt.'
}

Write-Host 'Speech Graph: http://127.0.0.1:8765'
& $projectPython -m uvicorn app.main:app --host 127.0.0.1 --port 8765
