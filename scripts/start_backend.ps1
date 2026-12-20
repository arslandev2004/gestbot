# Starts the Gestro backend. Works from any folder:
#   powershell -File C:\Users\miana\OneDrive\Desktop\proejcts\gestbot\scripts\start_backend.ps1
# Allows the Vite dev page (http://127.0.0.1:5173) to talk to the backend.
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not $env:GESTRO_ALLOWED_ORIGINS) { $env:GESTRO_ALLOWED_ORIGINS = "http://127.0.0.1:5173" }
& "$root\.venv\Scripts\python.exe" "$root\backend\run.py"
