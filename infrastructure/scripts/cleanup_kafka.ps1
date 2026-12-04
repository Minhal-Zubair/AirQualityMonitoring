$ErrorActionPreference = "Stop"
$compose = Join-Path $PSScriptRoot "..\kafka\docker-compose.yml"
Write-Warning "DESTRUCTIVE: this removes the Kafka container AND its persistent data volume."
$confirm = Read-Host "Type DELETE-KAFKA-DATA to continue"
if ($confirm -ne "DELETE-KAFKA-DATA") { Write-Host "Cancelled. No data was deleted."; exit 0 }
docker compose -f $compose down -v
if ($LASTEXITCODE -ne 0) { throw "Kafka cleanup failed (exit $LASTEXITCODE)" }
Write-Host "[PASS] Kafka container and persistent volume removed."
