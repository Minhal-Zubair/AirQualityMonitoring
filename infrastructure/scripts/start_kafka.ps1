$ErrorActionPreference = "Stop"
$compose = Join-Path $PSScriptRoot "..\kafka\docker-compose.yml"
Write-Host "[M5] Starting Kafka..."
docker compose -f $compose up -d
if ($LASTEXITCODE -ne 0) { throw "docker compose up failed (exit $LASTEXITCODE)" }
Write-Host "[M5] Waiting for Kafka health..."
for ($i = 0; $i -lt 30; $i++) {
    $status = docker inspect --format '{{.State.Health.Status}}' airpulse-kafka 2>$null
    if ($LASTEXITCODE -eq 0 -and $status -eq "healthy") {
        Write-Host "[PASS] Kafka is healthy."
        exit 0
    }
    Start-Sleep -Seconds 2
}
docker compose -f $compose ps
throw "Kafka did not become healthy within 60 seconds. Check: docker compose -f `"$compose`" logs --tail=80 kafka"
