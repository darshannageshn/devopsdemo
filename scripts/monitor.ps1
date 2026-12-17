$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
$ErrorActionPreference='Continue';$Container='student-portal-production';$failed=$false
Write-Output "=== Monitoring $(Get-Date -Format s) ==="
$running=docker ps --filter "name=^/$Container$" --filter status=running --format '{{.Names}}'
if($running -ne $Container){Write-Output 'FAIL | container stopped';$failed=$true}else{Write-Output 'PASS | container running'}
$state=docker inspect -f '{{.State.Health.Status}}' $Container 2>$null
if($state -ne 'healthy'){Write-Output "FAIL | Docker health=$state";$failed=$true}else{Write-Output 'PASS | Docker health healthy'}
try{$h=Invoke-RestMethod http://127.0.0.1:5000/health -TimeoutSec 5;if($h.status -eq 'healthy'){Write-Output "PASS | health endpoint version=$($h.version) env=$($h.environment)"}else{$failed=$true;Write-Output 'FAIL | health endpoint'}}catch{$failed=$true;Write-Output "FAIL | health endpoint $_"}
Write-Output '--- CPU and memory ---';docker stats --no-stream $Container
Write-Output '--- Recent logs ---';docker logs --tail 12 $Container 2>&1
if($failed){Write-Output 'MONITORING RESULT: UNHEALTHY';exit 1};Write-Output 'MONITORING RESULT: HEALTHY';exit 0

