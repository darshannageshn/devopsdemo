# Student Academic Portal — team edition

A classroom project demonstrating a secure, multi-stage CI/CD workflow with Git/GitHub, Jenkins, Docker and Selenium. The application is now a persistent, role-based student management portal. No additional DevOps platform or database server is required.

## Start on Windows

Team: Akshay Kumar M S (4TV24CS014), Darshan Nagesh (4TV24CS041), Dhanush A Kumar (4TV24CS044). The public-facing HTML shows no version number; the internal `/health` version is retained for release tests and rollback.

Read `START_HERE.txt` for the exact commands and demo accounts. The Docker containers bind to localhost only. Fresh databases have three fictional student accounts (the first is named Akshay) and one administrator. Actual USN and academic data were not provided; the sample values are placeholders.

## What is new

- Admin: add, edit, search by name or USN, delete with confirmation, update marks/attendance/semester/course/email, and manage individual student credentials.
- Student: sign in independently and view only their own academic record.
- Security: PBKDF2-SHA256 salted password hashes, role authorization on the server, CSRF tokens, POST-only logout/deletion, parameterized SQLite values, input checks, security headers, per-environment persistent session key. Default credentials are classroom-only. No TLS, rate limiting, account recovery, or production-grade audit system is provided.
- Persistence: named volumes `akshay-portal-production-v2` and `akshay-portal-staging-v2`. Container recreation and image replacement do not erase records. Seed accounts initialize once; editing/deletion persists. Staging and production data are deliberately isolated.
- DevOps: Git checkout, source and application checks, Docker build, staging deploy/health, 12 Selenium scenarios, production deploy, version verification/rollback, monitoring. Selenium is explicitly restricted to staging and removes its temporary test student.

## Pipeline setup (once on Windows)

Install Git for Windows, Java 21, Python 3.12, Docker Desktop and Google Chrome. See `Dependencies_for_Friends_PC.txt`. From the extracted project folder in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
New-Item -ItemType Directory -Force .tools | Out-Null
Invoke-WebRequest https://get.jenkins.io/war-stable/2.580.3/jenkins.war -OutFile .tools/jenkins.war
(Get-FileHash .tools/jenkins.war -Algorithm SHA256).Hash
```

Compare the hash against the official release listing https://get.jenkins.io/war-stable/2.580.3/ (the original handoff listed `39f69dbd41d78b050183684f81e2eb581bf032ed1c529e5d8fa8884b5fd062e2`; verify before execution). Then:

```powershell
.\start-jenkins.ps1
Get-Content .\.jenkins-home\secrets\initialAdminPassword
```

Open http://127.0.0.1:8080; unlock Jenkins; install suggested plugins and ensure Git, Pipeline, Credentials and PowerShell steps are available. Use a Windows agent with Git, Java, Python and Docker available to the Jenkins process. Ensure Chrome is installed for the same Windows account. Keep Docker Desktop running.

### Put the upgraded files into GitHub

The ZIP contains no `.git` history and does not modify your original private repository. Create a new empty private GitHub repository (recommended, e.g. `Akshay-Student-Portal-v2`) or commit these files on a new branch of your existing repo. For a new empty repository, from the extracted folder:

```powershell
git init -b main
git add .
git commit -m "Upgrade Akshay student portal to v2"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

Replace the placeholder URL with your authorized repository URL. If Git requests identity, configure your own name and email. Authenticate via Git Credential Manager. Do not commit tokens. The `.gitignore` excludes databases, session keys, local Jenkins files and generated evidence. A separate repository avoids overwriting the original project.

In Jenkins: New Item > Pipeline > Pipeline script from SCM > Git. Enter the new repository URL, configure an authorized GitHub read credential (username/password credential with personal access token as password for HTTPS private repository), branch `*/main`, script path `Jenkinsfile`. Save and run Build Now / Build with Parameters. Both demo-failure parameters should be false for the first successful run. Jenkins polls the configured branch; an initial successful checkout is required.

### One integrated demo (recommended)

1. Open production and show the admin student list. Check the internal version at `/health`. Add a manual demonstration record and keep it for the next step.
2. In `app/app.py`, change the default version `2.0.0` to `2.0.1`. In `app/templates/index.html`, optionally change a heading without breaking test assertions. Commit and push.
3. Trigger Jenkins (or show polling starting the build). Show checkout > validation > Docker build > staging > Selenium > production > health > monitoring. Selenium should report 12/12 passed; results archived by Jenkins.
4. Refresh production: the updated content appears (if changed) and the demonstration record remains. Verify the new version in production health JSON at `/health`, not on the page.
5. Run with `DEMO_FORCE_SELENIUM_FAILURE=true` only: version assertion fails, production stages do not run. The existing production remains available.
6. After a successful baseline, run with `DEMO_FORCE_PRODUCTION_FAILURE=true` only: production version verification fails and `scripts/deploy.ps1` attempts to restore the previous immutable image ID and version, then checks its health. The Jenkins build is expected to fail even if rollback succeeds. This demo is not zero-downtime. It assumes compatible database schemas (v2.x); future schema changes require migrations/backups.
7. Reset both flags to false. Run `./scripts/monitor.ps1` or configure a second Pipeline from SCM with script path `scripts/monitor.Jenkinsfile` to monitor production every five minutes. Run monitoring after Docker's health status is healthy.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_store.py' -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_app.py' -v
$env:TEST_BASE_URL='http://127.0.0.1:5001'
$env:EXPECTED_VERSION='2.0.0'
$env:HEADLESS='0'
.\.venv\Scripts\python.exe tests\test_portal.py
```

The default staging accounts must remain available with their original passwords (do not manually edit the seeded staging accounts before testing). For a future version change, set EXPECTED_VERSION accordingly. `Evidence/` includes the earlier checks and the latest verification notes. The final standalone Selenium suite ran successfully in Linux (12/12 scenarios), the intentional failure gate produced exactly the expected single failure, and Flask/database tests passed (10/10). See Demo/04_SELENIUM/Saved_Runs and Gate_Runs. Windows batch, Docker and Jenkins execution still require the corresponding Windows demo PC.

## Data and stopping

`./stop.ps1` removes only the two portal containers; it preserves the volumes. `./stop-jenkins.ps1` stops this project's Jenkins instance. Starting the new ZIP replaces the previous project containers, but v2 uses new named volumes. Do not run the old v1 start script again unless intentionally switching releases. Do not remove the volumes unless you want to erase all student records. For backups, stop the app first and export the volume contents using Docker Desktop. No real student data should be stored without proper production security and backup controls.

The original ZIP remains your record of the v1 report/screenshots. They are intentionally not included as v2 proof. Update your submission report with real screenshots and the new test outputs after executing v2.

## One-click demo folders

Use START_DEMO_HERE.txt and the numbered Windows launchers under Demo/. The local portal and Selenium demonstrations can be run independently from Docker and Jenkins. Saved HTML reports are historical execution evidence.
