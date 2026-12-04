$ErrorActionPreference = "Stop"
$compose = Join-Path $PSScriptRoot "..\kafka\docker-compose.yml"
Write-Host "[M5] Restarting Kafka..."
docker compose -f $compose restart
if ($LASTEXITCODE -ne 0) { throw "docker compose restart failed (exit $LASTEXITCODE)" }
Write-Host "[PASS] Restart command completed. Check health with .\infrastructure\scripts\verify_topics.ps1"
