$ErrorActionPreference = "SilentlyContinue"
$Ports = @(8001, 5173)

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendPath = Join-Path $projectRoot "backend"
$frontendPath = Join-Path $projectRoot "frontend"

$devProcesses = Get-CimInstance Win32_Process | Where-Object {
  $cmd = $_.CommandLine
  if (-not $cmd) { return $false }
  (
    ($cmd -like "*uvicorn main:app*" -and $cmd -like "*$backendPath*") -or
    ($cmd -like "*npm run dev*" -and $cmd -like "*$frontendPath*")
  )
}

foreach ($proc in $devProcesses) {
  Write-Host "Stopping old dev process PID $($proc.ProcessId)"
  Stop-Process -Id $proc.ProcessId -Force
}

Start-Sleep -Milliseconds 500

for ($round = 1; $round -le 2; $round++) {
  $stoppedAny = $false
  foreach ($port in $Ports) {
    $connections = Get-NetTCPConnection -LocalPort $port | Where-Object { $_.OwningProcess -gt 0 }
    foreach ($conn in $connections) {
      Write-Host "Port $port is in use by PID $($conn.OwningProcess), stopping it..."
      Stop-Process -Id $conn.OwningProcess -Force
      $stoppedAny = $true
    }
  }

  if (-not $stoppedAny) {
    break
  }
  Start-Sleep -Milliseconds 500
}
