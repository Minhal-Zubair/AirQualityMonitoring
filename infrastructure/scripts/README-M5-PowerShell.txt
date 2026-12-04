AirPulse Pakistan - M5 PowerShell helpers

These .ps1 scripts are Windows PowerShell counterparts to the existing .sh scripts.
Keep using the .sh scripts from WSL/Linux. Do not run .sh files directly in PowerShell.

Run all commands from the project root:
  .\infrastructure\scripts\start_kafka.ps1
  .\infrastructure\scripts\create_topics.ps1
  .\infrastructure\scripts\verify_topics.ps1
  .\infrastructure\scripts\smoke_test_kafka.ps1

Other operations:
  .\infrastructure\scripts\stop_kafka.ps1
  .\infrastructure\scripts\restart_kafka.ps1
  .\infrastructure\scripts\cleanup_kafka.ps1

If PowerShell blocks local scripts, run:
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

This affects only the current PowerShell window. Do not run cleanup_kafka.ps1 unless
you intentionally want to delete Kafka's persistent data volume.
