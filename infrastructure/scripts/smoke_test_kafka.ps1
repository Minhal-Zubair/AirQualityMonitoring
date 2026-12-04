$ErrorActionPreference = "Stop"
$container = "airpulse-kafka"
$bootstrap = "localhost:9092"
$topic = "airpulse-smoke-" + ([guid]::NewGuid().ToString("N").Substring(0, 10))
$message = "AirPulse-M5-Smoke-" + [guid]::NewGuid().ToString("N")
$tempFile = Join-Path $env:TEMP ($topic + ".txt")
try {
    $health = docker inspect --format '{{.State.Health.Status}}' $container 2>$null
    if ($LASTEXITCODE -ne 0 -or $health -ne "healthy") { throw "Kafka is not healthy." }

    Write-Host "[M5] Creating temporary smoke-test topic: $topic"
    docker exec $container /opt/kafka/bin/kafka-topics.sh --bootstrap-server $bootstrap --create --topic $topic --partitions 1 --replication-factor 1
    if ($LASTEXITCODE -ne 0) { throw "Could not create temporary topic." }

    Set-Content -Path $tempFile -Value $message -NoNewline -Encoding ascii
    Write-Host "[M5] Producing test message..."
    cmd.exe /c "type `"$tempFile`" | docker exec -i $container /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server $bootstrap --topic $topic"
    if ($LASTEXITCODE -ne 0) { throw "Producer command failed." }

    Write-Host "[M5] Consuming test message..."
    $received = docker exec $container /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server $bootstrap --topic $topic --from-beginning --max-messages 1 --timeout-ms 15000
    if ($LASTEXITCODE -ne 0) { throw "Consumer command failed or timed out." }
    if (($received -join "`n").Trim() -ne $message) {
        throw "Received message did not match. Expected '$message'; got '$($received -join ', ')'."
    }
    Write-Host "[PASS] Kafka produced and consumed the exact test message."
}
finally {
    if (Test-Path $tempFile) { Remove-Item $tempFile -Force }
    docker exec $container /opt/kafka/bin/kafka-topics.sh --bootstrap-server $bootstrap --delete --topic $topic 2>$null | Out-Null
}
