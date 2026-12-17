param([switch]$Open, [switch]$SkipTests)
$ErrorActionPreference='Stop'
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
$root=$PSScriptRoot
function Assert-Native($message) { if ($LASTEXITCODE -ne 0) { throw $message } }
Write-Host 'Starting Akshay Student Academic Portal v2...'
docker info --format '{{.ServerVersion}}'; Assert-Native 'Start Docker Desktop (Linux engine) first.'
if (!$SkipTests) {
    py -3.12 --version; Assert-Native 'Install Python 3.12: py install 3.12'
    $python=Join-Path $root '.venv\Scripts\python.exe'
    if (!(Test-Path $python)) { py -3.12 -m venv (Join-Path $root '.venv'); Assert-Native 'Virtual environment creation failed.' }
    & $python -m pip install --disable-pip-version-check -r (Join-Path $root 'requirements-dev.txt'); Assert-Native 'Python dependency install failed.'
}
docker build -t student-academic-portal:local-v2 $root; Assert-Native 'Docker build failed.'
foreach ($target in @('staging','production')) {
    $container="student-portal-$target"; $volume="akshay-portal-$target-v2"; $port=5001
    if ($target -eq 'production') { $port=5000 }
    docker volume create $volume | Out-Null; Assert-Native 'Volume creation failed.'
    $existing=docker ps -aq --filter "name=^/$container$"; Assert-Native 'Docker inspection failed.'
    if ($existing) { docker rm -f $container | Out-Null; Assert-Native 'Container removal failed.' }
    docker run -d --name $container --restart unless-stopped -p "127.0.0.1:${port}:5000" -v "${volume}:/srv/portal/data" -e "DEPLOYMENT_ENV=$target" student-academic-portal:local-v2
    Assert-Native "Failed to start $target. Check port $port."
    $ready=$false
    for ($i=0;$i -lt 30;$i++) { try { $h=Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 2; if ($h.status -eq 'healthy' -and $h.environment -eq $target) { $ready=$true; break } } catch {} ; Start-Sleep 2 }
    if (!$ready) { docker logs $container; throw "$target failed health check" }
}
Write-Host 'Production: http://127.0.0.1:5000 | Staging: http://127.0.0.1:5001'
Write-Host 'Admin: admin / admin123 | Student: student / demo123 (fresh volumes only)'
if ($Open) { Start-Process 'http://127.0.0.1:5000' }
