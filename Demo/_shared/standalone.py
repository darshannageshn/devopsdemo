"""Local-only, standalone demos; no dependency on Docker or Jenkins."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import html
import json
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'Demo' / '04_SELENIUM'
DATA = ROOT / 'data'
VERSION = re.search(r"VERSION = os.environ.get\('APP_VERSION', '([0-9.]+)'\)", (ROOT/'app/app.py').read_text()).group(1)

def run(cmd, **kwargs):
    return subprocess.run(cmd, cwd=ROOT, **kwargs)

def server(db, environment, port=0):
    os.environ.update(DEPLOYMENT_ENV=environment, APP_VERSION=VERSION,
                      DEMO_ADMIN_PASSWORD='admin123', DEMO_PASSWORD='demo123',
                      COOKIE_SECURE='0')
    from app.app import create_app
    import app.app as portal
    portal.ENVIRONMENT = environment
    portal.VERSION = VERSION
    from werkzeug.serving import make_server
    app = create_app({'DATABASE': str(db)})
    return make_server('127.0.0.1', port, app, threaded=True)

def open_browser(path):
    webbrowser.open(path.as_uri() if isinstance(path, Path) else path)

def manual(no_browser=False):
    db = DATA / 'manual-demo' / 'portal.sqlite3'
    s = server(db, 'local', 5090)
    url = 'http://127.0.0.1:5090'
    print(f'Portal running: {url}\nAdmin: admin / admin123 | Student: student / demo123\nCtrl+C or close this window to stop. Data is retained. This is the local Python demo, not Docker production.', flush=True)
    if not no_browser:
        open_browser(url)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        s.server_close()
    return 0

def report(directory, label, code):
    stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    result = directory/'selenium-results.json'
    rows = []
    if result.exists():
        data = json.loads(result.read_text(encoding='utf-8'))
        summary = f"{data['passed']}/{data['total']} passed"
        rows = data['results']
    else:
        summary = 'No completed Selenium test result. See console log for the setup error.'
    h = html.escape
    body = ''.join(f"<tr><td>{h(x['name'])}</td><td class={'ok' if x['passed'] else 'fail'}>{'PASS' if x['passed'] else 'FAIL'}</td><td>{h(x.get('detail',''))}</td></tr>" for x in rows)
    images = ''.join(f'<figure><a href="{h(p.name)}"><img src="{h(p.name)}" alt="{h(p.stem)}"></a><figcaption>{h(p.stem.replace("selenium-","").replace("-"," "))}</figcaption></figure>' for p in sorted(directory.glob('selenium-*.png')))
    page = f"""<!doctype html><meta charset="utf-8"><title>Saved Selenium result</title>
<style>body{{font:16px system-ui;background:#f4efe5;color:#292720;max-width:1100px;margin:32px auto;padding:20px}}h1{{font-size:36px}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #d0c5b3;padding:12px;text-align:left;overflow-wrap:anywhere}}.ok{{color:#176e41;font-weight:bold}}.fail{{color:#a22a2a;font-weight:bold}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}}figure{{margin:0}}img{{width:100%;border:1px solid #b6aa98}}a{{color:#165c84}}.note{{padding:16px;background:#fff;border-left:4px solid #967953}}</style>
<h1>Student Academic Portal | Selenium</h1><p>Akshay Kumar M S · Darshan Nagesh · Dhanush A Kumar</p>
<div class="note"><b>Saved execution — not a live test.</b> {h(label)}<br>UTC: {h(stamp)} · {h(platform.system())} · Python process exit code: {code}</div>
<h2>{h(summary)}</h2><p><a href="console.log">Actual console output</a>{' · <a href="selenium-results.json">Raw JSON</a>' if result.exists() else ''}</p>
<table><tr><th>Scenario</th><th>Result</th><th>Details</th></tr>{body}</table><h2>Actual browser screenshots</h2><section>{images or '<p>No screenshots were produced.</p>'}</section>"""
    (directory/'results.html').write_text(page, encoding='utf-8')

def selenium(headless=False, fail_gate=False, no_browser=False):
    parent = OUT / ('Gate_Runs' if fail_gate else 'Saved_Runs')
    parent.mkdir(parents=True, exist_ok=True)
    directory = parent / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    directory.mkdir()
    with tempfile.TemporaryDirectory(prefix='portal-selenium-') as tmp:
        s = server(Path(tmp)/'portal.sqlite3', 'staging')
        url = f'http://127.0.0.1:{s.server_port}'
        thread = threading.Thread(target=s.serve_forever, daemon=True)
        thread.start()
        print('Independent temporary staging:', url, flush=True)
        env = os.environ.copy()
        env.update(TEST_BASE_URL=url, EXPECTED_VERSION='0.0.0' if fail_gate else VERSION,
                   HEADLESS='1' if headless else '0', SELENIUM_EVIDENCE_DIR=str(directory),
                   PYTHONUNBUFFERED='1', SE_AVOID_STATS='true')
        code = 1
        try:
            with (directory/'console.log').open('w',encoding='utf-8') as log:
                proc = subprocess.Popen([sys.executable, str(ROOT/'tests/test_portal.py')], cwd=ROOT,
                                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, encoding='utf-8', errors='replace')
                try:
                    for line in proc.stdout:
                        print(line,end='',flush=True); log.write(line); log.flush()
                    code = proc.wait()
                finally:
                    if proc.poll() is None:
                        proc.terminate(); proc.wait(timeout=10)
            if fail_gate:
                result = directory/'selenium-results.json'
                data = json.loads(result.read_text()) if result.exists() else {}
                failures = [r['name'] for r in data.get('results',[]) if not r['passed']]
                expected = (code != 0 and data.get('total') == 12 and failures == ['Expected application version'])
                msg = ('GATE PASS: deliberately failed version check; production promotion BLOCKED.'
                       if expected else 'Gate did not produce the expected failure; review the test output.')
                print(msg)
                with (directory/'console.log').open('a',encoding='utf-8') as log: log.write('\n'+msg+'\n')
                rc = 0 if expected else 1
            else:
                rc = code
        finally:
            s.shutdown(); thread.join(timeout=5); s.server_close()
        report(directory, 'Intentional quality gate demonstration on isolated staging; no production changes.' if fail_gate else 'Standalone live browser run on isolated temporary staging, with fictional data.', code)
        (parent/'LATEST.txt').write_text(directory.name+'\n', encoding='utf-8')
        if not fail_gate and code == 0:
            (parent/'LATEST_PASS.txt').write_text(directory.name+'\n', encoding='utf-8')
        print('Saved results:', directory/'results.html', flush=True)
        if not no_browser: open_browser(directory/'results.html')
        return rc

def saved(fail_gate=False, no_browser=False, successful=False):
    parent = OUT / ('Gate_Runs' if fail_gate else 'Saved_Runs')
    pointer = parent / ('LATEST_PASS.txt' if successful else 'LATEST.txt')
    if not pointer.exists():
        print('No saved run yet. Run the corresponding LIVE batch script once first.')
        return 1
    name = pointer.read_text().strip()
    if Path(name).name != name: raise ValueError('Invalid saved-run pointer')
    path = parent/name/'results.html'
    if not path.is_file(): print('Saved report missing. Run the live test again.'); return 1
    print('Opening SAVED result (no browser automation is being executed):',path)
    if not no_browser: open_browser(path)
    return 0

def git_demo():
    git = shutil.which('git')
    if not git:
        print('Install Git for Windows, then reopen this launcher.'); return 1
    parent = DATA/'git-demo'; parent.mkdir(parents=True,exist_ok=True)
    repo = Path(tempfile.mkdtemp(prefix='run-',dir=parent))
    def g(*args):
        print('> git '+' '.join(args),flush=True)
        subprocess.run([git,*args],cwd=repo,check=True)
    g('init','-b','main'); g('config','user.name','Student Portal Demo'); g('config','user.email','demo@example.invalid')
    shutil.copytree(ROOT/'app',repo/'app',ignore=shutil.ignore_patterns('__pycache__'))
    for name in ['Dockerfile','Jenkinsfile','requirements.txt']: shutil.copy2(ROOT/name,repo/name)
    g('add','.'); g('commit','-m','Initial Student Academic Portal')
    note = repo/'release-note.txt'; note.write_text('Demo: automate verification before production.\n')
    g('add','release-note.txt'); g('diff','--cached','--stat'); g('commit','-m','Add release note for CI pipeline')
    g('log','--oneline','-2'); g('status','--short')
    print('Real local Git commits created at:',repo,'\nNo GitHub push was performed. See GITHUB_SETUP.txt for the authorized remote setup.')
    return 0

def checks():
    for pattern in ('test_store.py','test_app.py'):
        if run([sys.executable,'-m','unittest','discover','-s','tests','-p',pattern,'-v']).returncode: return 1
    return 0

def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['manual','selenium','gate','saved','saved-pass','saved-gate','git','checks']); p.add_argument('--headless',action='store_true');p.add_argument('--no-browser',action='store_true')
    a=p.parse_args()
    if a.mode=='manual': return manual(a.no_browser)
    if a.mode in ('selenium','gate'): return selenium(a.headless,a.mode=='gate',a.no_browser)
    if a.mode.startswith('saved'): return saved(a.mode=='saved-gate',a.no_browser,a.mode=='saved-pass')
    if a.mode=='git': return git_demo()
    return checks()
if __name__=='__main__':
    raise SystemExit(main())
