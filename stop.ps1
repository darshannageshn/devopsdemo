$ErrorActionPreference='Stop'
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
foreach ($container in @('student-portal-staging','student-portal-production')) {
    $found=docker ps -aq --filter "name=^/$container$"
    if ($LASTEXITCODE -ne 0) { throw 'Docker engine unavailable.' }
    if ($found) { docker rm -f $container | Out-Null; if ($LASTEXITCODE -ne 0) { throw "Cannot remove $container" } }
}
Write-Host 'Portal containers removed. SQLite volumes retained. Jenkins is managed separately.'
