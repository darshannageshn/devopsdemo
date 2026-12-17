param()
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path -Parent $PSCommandPath
$JenkinsHome=Join-Path $ProjectRoot '.jenkins-home'
$listener=Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if(!$listener){Write-Host 'No Jenkins listener found on 127.0.0.1:8080';exit 0}
$owner=Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
if(!$owner -or $owner.CommandLine -notlike "*$JenkinsHome*"){throw "Port 8080 belongs to another process; refusing to stop it."}
Stop-Process -Id $owner.ProcessId -Force
for($i=0;$i -lt 15;$i++){
 if(!(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue)){Write-Host 'Project Jenkins stopped; the portal containers remain running.';exit 0}
 Start-Sleep 1
}
throw 'Jenkins process did not release port 8080.'
