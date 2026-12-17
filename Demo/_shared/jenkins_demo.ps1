$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $root
try {
    # Do not launch a second Jenkins if the user's installed instance is already running.
    try {
        $r=Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8080/login' -TimeoutSec 3
        if($r.Headers['X-Jenkins']){Start-Process 'http://127.0.0.1:8080';Write-Host 'Opened existing Jenkins. Follow JENKINS_SETUP.txt for the job.';exit 0}
    } catch {}
    $war=Join-Path $root '.tools\jenkins.war'
    if(!(Test-Path $war)){
        Write-Host 'Jenkins WAR is missing. If Jenkins is already installed, start your existing instance and run this launcher again.'
        Write-Host 'Otherwise download the official Jenkins WAR using the opened page and verify its SHA-256 against the official release listing.'
        New-Item -ItemType Directory -Force (Split-Path $war -Parent) | Out-Null
        Start-Process 'https://www.jenkins.io/download/'
        Write-Host "Save the verified WAR as: $war"
        Start-Process notepad.exe -ArgumentList ('"{0}"' -f (Join-Path $root 'Demo\05_JENKINS\JENKINS_SETUP.txt'))
        exit 1
    }
    # Separate process because the original launcher exits after its readiness check.
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'start-jenkins.ps1')
    if($LASTEXITCODE -ne 0){throw 'Jenkins startup failed.'}
    Start-Process 'http://127.0.0.1:8080'
    $password=Join-Path $root '.jenkins-home\secrets\initialAdminPassword'
    if(Test-Path $password){Write-Host 'For first-time unlock, open .jenkins-home\secrets\initialAdminPassword locally. Do not share it.'}
    Write-Host 'Follow JENKINS_SETUP.txt for the initial Pipeline from SCM job.'
    exit 0
} catch {Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red;exit 1}
