param([Parameter(Mandatory=$true)][ValidateSet('start','inspect','rollback','monitor','stop')][string]$Action)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $root
$env:Path += ';C:\Program Files\Docker\Docker\resources\bin'
function Check($msg) { if ($LASTEXITCODE -ne 0) { throw $msg } }
function Health($envName) {
    $port=5000; if($envName -eq 'staging'){$port=5001}
    try {
        $h=Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 3
        if($h.status -eq 'healthy' -and $h.service -eq 'student-academic-portal' -and $h.environment -eq $envName){return $h}
    } catch {}
    return $null
}
function ContainerRunning($name) {
    $found=docker ps --filter "name=^/$name$" --format '{{.Names}}'
    Check 'Docker engine unavailable.'
    return ($found -eq $name)
}
function EnsurePortal {
    if ((Health 'production') -and (Health 'staging') -and (ContainerRunning 'student-portal-production') -and (ContainerRunning 'student-portal-staging')) {
        Write-Host 'Both portal environments already running. Reusing them without rebuilding.'
        return
    }
    & (Join-Path $root 'start.ps1') -SkipTests
    if (!(Health 'production') -or !(Health 'staging')) { throw 'Portal health verification failed.' }
}
function ShowDocker {
    Write-Host '--- Actual running containers ---'
    docker ps --filter 'name=student-portal-' --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
    Check 'Docker list failed.'
    Write-Host '--- Actual persistent volumes ---'
    docker volume ls --filter 'name=akshay-portal-'
    Check 'Docker volume list failed.'
    foreach ($e in @('staging','production')) {
        $h=Health $e
        if(!$h){throw "$e is unhealthy."}
        Write-Host "--- $e health ---"; $h | ConvertTo-Json
    }
}
try {
    docker info --format '{{.ServerVersion}}'; Check 'Start Docker Desktop with Linux containers first.'
    switch ($Action) {
        'start' { EnsurePortal; ShowDocker; Start-Process 'http://127.0.0.1:5000'; Start-Process 'http://127.0.0.1:5001' }
        'inspect' { EnsurePortal; ShowDocker }
        'monitor' {
            EnsurePortal
            $healthy=$false
            for($i=0;$i -lt 35;$i++){
                $state=docker inspect -f '{{.State.Health.Status}}' student-portal-production
                Check 'Cannot inspect container.'
                if($state -eq 'healthy'){$healthy=$true;break};Start-Sleep 2
            }
            if(!$healthy){throw 'Docker health status did not become healthy.'}
            $dir=Join-Path $root 'data\monitoring';New-Item -ItemType Directory -Force $dir | Out-Null
            $log=Join-Path $dir ('monitor-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.txt')
            # Child process prevents monitor.ps1 exit from suppressing wrapper error checking.
            & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts\monitor.ps1') 2>&1 | Tee-Object -FilePath $log
            Check 'Monitoring reports unhealthy.'
            Write-Host "Actual monitoring log: $log"
        }
        'rollback' {
            Write-Host 'This intentionally deploys a bad version and restores the previous production image. Student data stays in its existing volume. Do not run while Jenkins is building.'
            if((Read-Host 'Type ROLLBACK to continue') -ne 'ROLLBACK'){Write-Host 'Cancelled.';exit 0}
            EnsurePortal
            $previous=Health 'production'; if(!$previous){throw 'Old production not healthy; cannot demonstrate rollback.'}
            $oldImage=(docker inspect -f '{{.Image}}' student-portal-production).Trim();Check 'Old image inspection failed.'
            $tag='student-academic-portal:rollback-demo-'+(Get-Date -Format 'yyyyMMddHHmmss')
            docker build --label "portal.demo.rollback=$tag" -t $tag $root
            Check 'Candidate image build failed.'
            Write-Host "Before: image=$oldImage version=$($previous.version)"
            & (Join-Path $root 'scripts\deploy.ps1') -Target production -Image $tag -Version '9.9.9' -ForceFailure
            $expectedFailure=$false
            try { & (Join-Path $root 'scripts\deploy.ps1') -Target verify -Version '9.9.9' }
            catch {
                if($_.Exception.Message -like '*Candidate failed verification; previous release restored*'){$expectedFailure=$true;Write-Host $_.Exception.Message}
                else {throw}
            }
            $restored=Health 'production'
            $restoredImage=(docker inspect -f '{{.Image}}' student-portal-production).Trim();Check 'Restored image inspection failed.'
            if(!$expectedFailure -or !$restored -or $restored.version -ne $previous.version -or $restoredImage -ne $oldImage){throw 'Rollback verification failed.'}
            Remove-Item (Join-Path $root '.previous-production.json') -ErrorAction SilentlyContinue
            Write-Host "ROLLBACK PASS: previous image and version restored. Version=$($restored.version)"
            Start-Process 'http://127.0.0.1:5000'
        }
        'stop' { & (Join-Path $root 'stop.ps1') }
    }
    exit 0
} catch { Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red; exit 1 }
