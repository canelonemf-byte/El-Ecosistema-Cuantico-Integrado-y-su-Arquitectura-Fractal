# Script maestro de verificación local en Windows PowerShell (Python 3.14)
# Uso: .\scripts\verify_all_local.ps1

$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "."

Write-Host "1/6 - Auditoria pre-commit (BOT-GITHUB-05)..." -ForegroundColor Cyan
py -3.14 src/bots/repo_auditor.py

Write-Host "2/6 - Suite completa pytest..." -ForegroundColor Cyan
py -3.14 -m pytest -v

Write-Host "3/6 - Cierre maestro (convergencia, sensibilidad, calibracion y hash)..." -ForegroundColor Cyan
py -3.14 -m src.bots.closing_audit

Write-Host "4/6 - Benchmark unificado (11 bloques)..." -ForegroundColor Cyan
py -3.14 -m src.bots.run_all_benchmarks

Write-Host "5/6 - Verificacion estricto de hoja tecnica ULE/Zerodur..." -ForegroundColor Cyan
py -3.14 -m src.bots.check_datasheet --material ULE/Zerodur --mirror-r 99.85 --driver-noise-uv 5 --piezo-step-pm 10 --strict

Write-Host "6/6 - Verificacion de secretos / archivos sensibles..." -ForegroundColor Cyan
$secrets = Get-ChildItem -Recurse -Force -Include .env,*.key,*.pem | Select-Object -ExpandProperty FullName
if ($secrets) {
    Write-Host "ALERTA: archivos sensibles detectados: $secrets" -ForegroundColor Yellow
} else {
    Write-Host "OK: 0 archivos sensibles (.env, .key, .pem) en el arbol." -ForegroundColor Green
}

Write-Host "`nVERIFICACION LOCAL COMPLETADA CON EXITO." -ForegroundColor Green
