# Start SIXDX GridTwin AI (backend + built dashboard) on http://localhost:8800
# First run: creates the Python environment, installs packages and builds the dashboard.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path backend\.venv)) {
  py -3 -m venv backend\.venv
  backend\.venv\Scripts\python -m pip install -r backend\requirements.txt
}
if (-not (Test-Path frontend\dist\index.html)) {
  Push-Location frontend; npm install; npm run build; Pop-Location
}
Write-Host 'Open http://localhost:8800  (Ctrl+C to stop)'
backend\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8800
