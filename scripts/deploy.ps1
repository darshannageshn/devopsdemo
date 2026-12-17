param([Parameter(Mandatory=$true)][ValidateSet('staging','production','verify','rollback')][string]$Target, [string]$Image, [string]$Version, [switch]$ForceFailure)
$ErrorActionPreference='Stop'
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
$stateFile=Join-Path (Split-Path $PSScriptRoot -Parent) '.previous-production.json'
function Assert-Native($message) { if ($LASTEXITCODE -ne 0) { throw $message } }
function Remove-Container($name) {
    $found=docker ps -aq --filter "name=^/$name$"; Assert-Native 'Docker inspection failed.'
    if ($found) { docker rm -f $name | Out-Null; Assert-Native "Could not remove $name" }
}
function Deploy($environment,$imageRef,$appVersion) {
    $name="student-portal-$environment"; $port=5001; if ($environment -eq 'production') { $port=5000 }
    $volume="akshay-portal-$environment-v2"
    docker volume create $volume | Out-Null; Assert-Native 'Volume creation failed.'
    Remove-Container $name
    docker run -d --name $name --restart unless-stopped -p "127.0.0.1:${port}:5000" -v "${volume}:/srv/portal/data" -e "DEPLOYMENT_ENV=$environment" -e "APP_VERSION=$appVersion" $imageRef
    Assert-Native "Container deployment failed: $environment"
}
function Wait-Health($environment,$expected) {
    $port=5001; if ($environment -eq 'production') { $port=5000 }
    for ($i=0;$i -lt 20;$i++) {
        try { $h=Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 2; if ($h.status -eq 'healthy' -and $h.version -eq $expected -and $h.environment -eq $environment) { Write-Host "Health PASS: $environment $expected"; return $true } } catch {}
        Start-Sleep 2
    }
    return $false
}
function Restore-Production {
    if (!(Test-Path $stateFile)) { throw 'No previous production state. Rollback unavailable.' }
    $old=Get-Content -Raw $stateFile | ConvertFrom-Json
    if (!$old.image) { Remove-Container 'student-portal-production'; throw 'No previous production image. Failed candidate removed.' }
    Deploy 'production' $old.image $old.version
    if (!(Wait-Health 'production' $old.version)) { throw 'Rollback deployment did not pass health verification.' }
    Write-Host "ROLLBACK SUCCESS: $($old.version)"
}
switch ($Target) {
    'staging' { Deploy 'staging' $Image $Version; if (!(Wait-Health 'staging' $Version)) { docker logs student-portal-staging; throw 'Staging health check failed.' } }
    'production' {
        $old=@{image='';version=''}
        $found=docker ps -aq --filter 'name=^/student-portal-production$'; Assert-Native 'Docker inspection failed.'
        if ($found) {
            $old.image=(docker inspect -f '{{.Image}}' student-portal-production).Trim(); Assert-Native 'Previous image inspection failed.'
            try { $old.version=(Invoke-RestMethod 'http://127.0.0.1:5000/health' -TimeoutSec 3).version } catch {
                $cfg=docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' student-portal-production; Assert-Native 'Previous version inspection failed.'
                $v=$cfg | Where-Object { $_ -like 'APP_VERSION=*' } | Select-Object -First 1
                if ($v) { $old.version=$v.Split('=',2)[1] }
            }
            if (!$old.version) { throw 'Cannot determine previous production version; leaving existing container untouched.' }
        }
        $old | ConvertTo-Json | Set-Content -Encoding UTF8 $stateFile
        $deployVersion=$Version; if ($ForceFailure) { $deployVersion='rollback-demo-mismatch' }
        try { Deploy 'production' $Image $deployVersion } catch { $failure=$_; Restore-Production; throw $failure }
    }
    'verify' {
        if (!(Wait-Health 'production' $Version)) { Restore-Production; throw 'Candidate failed verification; previous release restored.' }
        Remove-Item $stateFile -ErrorAction SilentlyContinue
    }
    'rollback' { Restore-Production }
}
