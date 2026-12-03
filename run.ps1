[CmdletBinding()]
param(
    [ValidateSet('native', 'ollama', 'baseline', 'gemini')][string]$Engine = 'native',
    [string]$ModelDirectory = '',
    [ValidateRange(0, 64)][int]$GpuLayers = 32,
    [ValidateRange(4096, 8192)][int]$ContextSize = 4096,
    [ValidateRange(1024, 65535)][int]$Port = 8765
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!$ModelDirectory) { $ModelDirectory = Join-Path (Split-Path $PSScriptRoot -Parent) 'gork-27b' }
$projectPython = '.\.venv\Scripts\python.exe'

if (!(Test-Path -LiteralPath $projectPython)) {
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if (!$launcher) { throw 'Install Python 3.12 with the Windows Python launcher, then run this script again.' }
    & $launcher.Source -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 environment. Check that py -3.12 works.' }
    & $projectPython -m pip install -r requirements-lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}

$projectPythonVersion = & $projectPython -c 'import sys; print(str(sys.version_info.major)+chr(46)+str(sys.version_info.minor))'
if ($LASTEXITCODE -ne 0 -or $projectPythonVersion -ne '3.12') {
    throw 'Speech Graph uses Python 3.12. Rename the existing .venv, then run this script to create a new one with py -3.12.'
}
& $projectPython -c 'import en_core_web_sm, fastapi, uvicorn'
if ($LASTEXITCODE -ne 0) {
    throw 'Speech Graph could not import its Python dependencies. Rename the existing .venv and run this script to reinstall from requirements-lock.txt.'
}

if ($Engine -eq 'native') {
    $nativeUrl = if ($env:SPEECH_GRAPH_NATIVE_URL) { $env:SPEECH_GRAPH_NATIVE_URL.TrimEnd('/') } else { 'http://127.0.0.1:8089' }
    & $projectPython -c 'from app.native import server_url; server_url()'
    if ($LASTEXITCODE -ne 0) { throw 'Invalid native model URL.' }
    function Test-NativeReady {
        try { return (Invoke-RestMethod -Uri "$nativeUrl/health" -TimeoutSec 3).status -eq 'ok' }
        catch { return $false }
    }
    if (!(Test-NativeReady)) {
        if ($nativeUrl -ne 'http://127.0.0.1:8089') { throw "Start your configured native runtime at $nativeUrl first." }
        $nativeLauncher = Join-Path $ModelDirectory 'Run-Gork.ps1'
        if (!(Test-Path -LiteralPath $nativeLauncher -PathType Leaf)) {
            throw 'Native model launcher missing. Use -ModelDirectory to select the gork-27b folder, or use -Engine baseline.'
        }
        if (!(Get-NetTCPConnection -LocalPort 8089 -State Listen -ErrorAction SilentlyContinue)) {
            & $nativeLauncher -GpuLayers $GpuLayers -ContextSize $ContextSize -Background
        }
        Write-Host 'Waiting for the native model to load...'
        $nativeDeadline = (Get-Date).AddMinutes(5)
        while (!(Test-NativeReady)) {
            if ((Get-Date) -gt $nativeDeadline) { throw "Native model did not become ready. Check .runtime/logs in $ModelDirectory." }
            Start-Sleep -Seconds 2
        }
    }
    $nativeProperties = Invoke-RestMethod -Uri "$nativeUrl/props" -TimeoutSec 5
    if ($nativeProperties.default_generation_settings.n_ctx -lt 4096) {
        throw 'The native model needs 4096 context tokens. Stop it with Stop-Gork.ps1 and restart this launcher.'
    }
    Write-Host "Native model ready at $nativeUrl. Start with a short transcript."
} elseif ($Engine -eq 'ollama') {
    $ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
    if (!$ollamaCommand) { throw 'Ollama is not available on PATH. Use the native engine or install Ollama.' }
    try { $ollamaModels = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5 }
    catch { throw 'Start Ollama first, then run this launcher again.' }
    $ollamaModel = if ($env:SPEECH_GRAPH_MODEL) { $env:SPEECH_GRAPH_MODEL } else { 'qwen3:4b-instruct' }
    if ($ollamaModel -notin $ollamaModels.models.name) { throw "Ollama model not installed. Run: ollama pull $ollamaModel. Or use the native engine to reuse the GGUF." }
}

Write-Host "Speech Graph: http://127.0.0.1:$Port"
Write-Host "Select the $Engine extraction method in the workbench."
& $projectPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port
