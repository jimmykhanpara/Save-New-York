@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [SaveNYC] Virtual environment not found. Creating .venv and installing dependencies...
    python -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo [SaveNYC] Starting Operation: Save New York at http://127.0.0.1:8000 ...
echo [SaveNYC] API Docs available at http://127.0.0.1:8000/docs

REM Wait in background until /api/health responds before launching the browser (avoids connection-refused delay)
start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 40;$i++){try{$r=Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1;if($r.StatusCode -eq 200){Start-Process 'http://127.0.0.1:8000';break}}catch{};Start-Sleep -Milliseconds 150}"

".venv\Scripts\uvicorn.exe" main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 1
