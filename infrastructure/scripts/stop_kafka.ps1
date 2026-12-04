$ErrorActionPreference = "Stop"
$compose = Join-Path $PSScriptRoot "..\kafka\docker-compose.yml"
Write-Host "[M5] Stopping Kafka (persistent volume is preserved)..."
docker compose -f $compose stop
if ($LASTEXITCODE -ne 0) { throw "docker compose stop failed (exit $LASTEXITCODE)" }
Write-Host "[PASS] Kafka stopped. Persistent data was not deleted."
