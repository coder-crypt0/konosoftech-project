$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    python -m venv .venv
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
& .\.venv\Scripts\python.exe -c "import en_core_web_sm"
if ($LASTEXITCODE -ne 0) {
    & .\.venv\Scripts\python.exe -m spacy download en_core_web_sm
    if ($LASTEXITCODE -ne 0) { throw 'NLP model installation failed.' }
}
Write-Host 'Speech Graph: http://127.0.0.1:8765'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
