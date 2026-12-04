$ErrorActionPreference = "Stop"
$expected = @(
    "air-quality-raw",
    "air-quality-processed",
    "air-quality-alerts",
    "air-quality-dead-letter"
)
Write-Host "[M5] Checking Kafka broker..."
$health = docker inspect --format '{{.State.Health.Status}}' airpulse-kafka 2>$null
if ($LASTEXITCODE -ne 0 -or $health -ne "healthy") { throw "Kafka is not healthy (status: $health)" }
$actual = @(docker exec airpulse-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list)
if ($LASTEXITCODE -ne 0) { throw "Could not list Kafka topics." }
$missing = @($expected | Where-Object { $_ -notin $actual })
Write-Host "`nTopics currently on broker:"
$actual | ForEach-Object { Write-Host "  $_" }
if ($missing.Count -gt 0) { throw "Missing required topic(s): $($missing -join ', '). Run create_topics.ps1." }
Write-Host "`n[PASS] All four required topics exist."
