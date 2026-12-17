pipeline {
  agent any
  triggers { pollSCM('H/2 * * * *') }
  options { timestamps(); disableConcurrentBuilds(); timeout(time: 30, unit: 'MINUTES'); skipDefaultCheckout() }
  parameters {
    booleanParam(name:'DEMO_FORCE_SELENIUM_FAILURE', defaultValue:false, description:'Fail the version assertion and block production.')
    booleanParam(name:'DEMO_FORCE_PRODUCTION_FAILURE', defaultValue:false, description:'Fail production verification and restore previous image.')
  }
  environment { IMAGE='student-academic-portal'; STAGE='student-portal-staging'; PROD='student-portal-production' }
  stages {
    stage('1. GitHub source checkout') {
      steps {
        checkout scm
        script {
          env.GIT_SHORT=bat(returnStdout:true,script:'@git rev-parse --short HEAD').trim()
          env.APP_VERSION=powershell(returnStdout:true,script:'''$m=[regex]::Match((Get-Content app/app.py -Raw), "VERSION = os.environ.get[(]'APP_VERSION', '([0-9.]+)'[)]"); if (!$m.Success) { throw 'Application version not found' }; $m.Groups[1].Value''').trim()
          env.IMAGE_TAG="${env.BUILD_NUMBER}-${env.GIT_SHORT}"
          echo "Checkout ${env.GIT_SHORT}; version ${env.APP_VERSION}; image ${env.IMAGE_TAG}"
        }
      }
    }
    stage('2. Source and basic security validation') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        foreach ($f in @('app/app.py','app/store.py','Dockerfile','requirements.txt','tests/test_portal.py','scripts/deploy.ps1')) { if (!(Test-Path $f)) { throw "Missing $f" } }
        py -3.12 -m compileall -q app tests
        if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed' }
        if (!(Test-Path '.venv/Scripts/python.exe')) { py -3.12 -m venv .venv; if ($LASTEXITCODE -ne 0) { throw 'Virtual environment failed' } }
        & .venv/Scripts/python.exe -m pip install --disable-pip-version-check -r requirements-dev.txt
        if ($LASTEXITCODE -ne 0) { throw 'Dependencies failed' }
        & .venv/Scripts/python.exe -m unittest discover -s tests -p 'test_store.py' -v
        if ($LASTEXITCODE -ne 0) { throw 'Database checks failed' }
        & .venv/Scripts/python.exe -m unittest discover -s tests -p 'test_app.py' -v
        if ($LASTEXITCODE -ne 0) { throw 'Application security and functional checks failed' }
        Write-Host 'Source and application checks PASS.'
      ''' }
    }
    stage('3. Docker image build') {
      steps { powershell '''
        $env:Path += ';C:/Program Files/Docker/Docker/resources/bin'
        docker build --pull -t "$env:IMAGE`:$env:IMAGE_TAG" .
        if ($LASTEXITCODE -ne 0) { throw 'Docker build failed' }
      ''' }
    }
    stage('4. Staging deployment') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        & ./scripts/deploy.ps1 -Target staging -Image "$env:IMAGE`:$env:IMAGE_TAG" -Version $env:APP_VERSION
      ''' }
    }
    stage('5. Selenium browser tests') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        $env:TEST_BASE_URL='http://127.0.0.1:5001'; $env:EXPECTED_VERSION=$env:APP_VERSION; $env:HEADLESS='1'
        if ($env:DEMO_FORCE_SELENIUM_FAILURE -eq 'true') { $env:EXPECTED_VERSION='0.0.0' }
        & .venv/Scripts/python.exe tests/test_portal.py
        if ($LASTEXITCODE -ne 0) { throw 'Selenium failed; production deployment blocked' }
      ''' }
      post { always { archiveArtifacts artifacts:'Evidence/selenium-*', allowEmptyArchive:true } }
    }
    stage('6. Production deployment') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        & ./scripts/deploy.ps1 -Target production -Image "$env:IMAGE`:$env:IMAGE_TAG" -Version $env:APP_VERSION -ForceFailure:($env:DEMO_FORCE_PRODUCTION_FAILURE -eq 'true')
      ''' }
    }
    stage('7. Production health verification') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        & ./scripts/deploy.ps1 -Target verify -Version $env:APP_VERSION
      ''' }
    }
    stage('8. Deployment result and monitoring summary') {
      steps { powershell '''
        $ErrorActionPreference='Stop'
        $env:Path += ';C:/Program Files/Docker/Docker/resources/bin'
        for ($i=0;$i -lt 25;$i++) { if ((docker inspect -f '{{.State.Health.Status}}' $env:PROD) -eq 'healthy') { break }; Start-Sleep 2 }
        & ./scripts/monitor.ps1
        if ($LASTEXITCODE -ne 0) { throw 'Monitoring failed' }
      ''' }
    }
  }
  post { always { echo 'Pipeline finished. See stage logs and archived Selenium results.' } }
}
