# Fast local launcher for Operation: Save New York
$ProjectDir = if ($PSScriptRoot) { $PSScriptRoot } else { "C:\Users\JIMMY\Downloads\DEV_OR_DIE" }
Set-Location -Path $ProjectDir

if (-not (Test-Path ".\.venv\Scripts\uvicorn.exe")) {
    Write-Host "[SaveNYC] Setting up .venv and installing requirements..." -ForegroundColor Cyan
    & "C:\Users\JIMMY\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m venv .venv
    & ".\.venv\Scripts\pip.exe" install -r requirements.txt
}

Write-Host "[SaveNYC] Starting server at http://127.0.0.1:8000 (Swagger: /docs)" -ForegroundColor Green
Start-Job -ScriptBlock {
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/health" -UseBasicParsing -TimeoutSec 1
            if ($r.StatusCode -eq 200) { Start-Process "http://127.0.0.1:8000"; break }
        } catch {}
        Start-Sleep -Milliseconds 150
    }
} | Out-Null

& ".\.venv\Scripts\uvicorn.exe" main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 1
