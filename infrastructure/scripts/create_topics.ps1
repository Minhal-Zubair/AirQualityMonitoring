$ErrorActionPreference = "Stop"
$topics = @(
    "air-quality-raw",
    "air-quality-processed",
    "air-quality-alerts",
    "air-quality-dead-letter"
)
$container = "airpulse-kafka"
$bootstrap = "localhost:9092"
Write-Host "[M5] Creating required Kafka topics..."
$health = docker inspect --format '{{.State.Health.Status}}' $container 2>$null
if ($LASTEXITCODE -ne 0 -or $health -ne "healthy") {
    throw "Kafka container is not healthy. Start it first: .\infrastructure\scripts\start_kafka.ps1"
}
foreach ($topic in $topics) {
    docker exec $container /opt/kafka/bin/kafka-topics.sh --bootstrap-server $bootstrap --create --if-not-exists --topic $topic --partitions 2 --replication-factor 1
    if ($LASTEXITCODE -ne 0) { throw "Failed to create topic: $topic" }
}
Write-Host "[PASS] All required topics created or already existed."
