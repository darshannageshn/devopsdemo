pipeline {
 agent any
 triggers { cron('H/5 * * * *') }
 options { timestamps(); disableConcurrentBuilds(); timeout(time: 5, unit: 'MINUTES') }
 stages { stage('Production health and resource monitoring') { steps { powershell '''
   $ErrorActionPreference='Stop'
   & ./scripts/monitor.ps1
   if ($LASTEXITCODE -ne 0) { throw 'Production monitoring reported UNHEALTHY' }
 ''' } } }
}
