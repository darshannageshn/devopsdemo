param()
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path -Parent $PSCommandPath
$JenkinsHome=Join-Path $ProjectRoot '.jenkins-home'
New-Item -ItemType Directory -Force $JenkinsHome | Out-Null
$War=Join-Path $ProjectRoot '.tools\jenkins.war'
$Java=(Get-Command java.exe -ErrorAction Stop).Source
if(!(Test-Path $War)){throw "Jenkins WAR is missing: $War"}
$listener=Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if($listener){
 $owner=Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
 if($owner.CommandLine -like "*$JenkinsHome*"){Write-Host 'Jenkins is already running at http://127.0.0.1:8080';exit 0}
 throw "Port 8080 is occupied by another process (PID $($listener.OwningProcess))."
}
Get-ChildItem Env: | Where-Object Name -Like 'GIT_CONFIG_*' | ForEach-Object {Remove-Item ("Env:"+$_.Name)}
$out=Join-Path $JenkinsHome 'jenkins.stdout.log'
$err=Join-Path $JenkinsHome 'jenkins.stderr.log'
$p=Start-Process -FilePath $Java -ArgumentList @("-DJENKINS_HOME=`"$JenkinsHome`"",'-jar',"`"$War`"",'--httpListenAddress=127.0.0.1','--httpPort=8080') -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
for($i=0;$i -lt 45;$i++){
 try{$r=Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8080/login' -TimeoutSec 2;if($r.StatusCode -eq 200){Write-Host "Jenkins is ready at http://127.0.0.1:8080 (PID $($p.Id))";exit 0}}catch{}
 Start-Sleep 2
}
throw "Jenkins did not become ready. Review $err"
