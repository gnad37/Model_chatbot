$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Chua tim thay .venv. Vui long chay: python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path (Join-Path $RootDir "data\index\chunks.json"))) {
    Write-Host "Dang xay dung chi muc Vector & BM25 lan dau..." -ForegroundColor Cyan
    & $VenvPython scripts/build_index.py
}

Write-Host "Khoi dong he thong AI-Assisted Technical Reporting tai http://127.0.0.1:8000" -ForegroundColor Green
& $VenvPython -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --reload
