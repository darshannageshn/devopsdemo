"""Run against staging only. Disposable unique student, cleaned up after tests."""
import json
import os
from pathlib import Path
import sys
import urllib.request
import uuid
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE = os.environ.get('TEST_BASE_URL', 'http://127.0.0.1:5001').rstrip('/')
VERSION = os.environ.get('EXPECTED_VERSION', '2.0.0')
EVIDENCE = Path(os.environ.get('SELENIUM_EVIDENCE_DIR', str(Path(__file__).resolve().parents[1] / 'Evidence')))
ADMIN_PASS = os.environ.get('DEMO_ADMIN_PASSWORD', 'admin123')
STUDENT_PASS = os.environ.get('DEMO_PASSWORD', 'demo123')


def main():
    EVIDENCE.mkdir(exist_ok=True)
    for path in EVIDENCE.glob('selenium-*'):
        if path.is_file():
            path.unlink()
    with urllib.request.urlopen(BASE+'/health', timeout=5) as response:
        health = json.load(response)
    if health.get('environment') != 'staging':
        raise RuntimeError('Refusing to run write tests outside staging.')
    options = webdriver.ChromeOptions()
    if os.environ.get('HEADLESS','1') == '1':
        options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--window-size=1440,1000')
    if os.environ.get('CHROME_BINARY'):
        options.binary_location = os.environ['CHROME_BINARY']
    driver = os.environ.get('CHROMEDRIVER')
    browser = webdriver.Chrome(service=Service(driver) if driver else Service(), options=options)
    browser.set_page_load_timeout(30)
    wait = WebDriverWait(browser, 10, ignored_exceptions=(WebDriverException,))
    results = []
    suffix = uuid.uuid4().hex[:10]
    username, usn, pwd = 'qa_'+suffix, 'QA'+suffix.upper(), 'TestDemo123!'

    def check(name, fn):
        try:
            fn()
            results.append(dict(name=name, passed=True))
            print('PASS | '+name)
        except Exception as exc:
            results.append(dict(name=name, passed=False, detail=str(exc)))
            print(f'FAIL | {name} | {exc}')
            browser.save_screenshot(str(EVIDENCE/f'selenium-failure-{len(results)}.png'))

    def snap(name):
        browser.save_screenshot(str(EVIDENCE/f'selenium-{name}.png'))

    def field(name, value):
        e = wait.until(EC.visibility_of_element_located((By.ID, name)))
        e.clear()
        e.send_keys(str(value))

    def click(selector, ready=None, url_suffix=None):
        element = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
        old_page = browser.find_element(By.TAG_NAME, 'html')
        element.click()
        # These are links or form submits that navigate (including same-URL login failures).
        wait.until(EC.staleness_of(old_page))
        wait.until(lambda b: b.execute_script('return document.readyState') == 'complete')
        if url_suffix:
            wait.until(lambda b: b.current_url.endswith(url_suffix))
        if ready:
            wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ready)))

    def login(role, user, password):
        browser.delete_all_cookies()
        browser.get(BASE+'/login?role='+role)
        field('username', user); field('password', password); click('button[type=submit]')
        wait.until(lambda b: b.current_url.endswith(('/admin','/dashboard')) or bool(b.find_elements(By.CLASS_NAME,'error')))

    def admin():
        login('admin','admin',ADMIN_PASS)
        wait.until(lambda b: b.current_url.endswith('/admin'))

    def row():
        return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR,f'tr[data-usn="{usn}"]')))

    def homepage():
        browser.get(BASE+'/'); assert 'Student Academic Portal' in browser.title
        assert browser.find_element(By.TAG_NAME,'h1').is_displayed(); snap('homepage')

    def guest():
        browser.delete_all_cookies(); browser.get(BASE+'/admin'); assert '/login' in browser.current_url
        browser.get(BASE+'/dashboard'); assert '/login' in browser.current_url

    def invalid():
        login('student','wrong-user','wrong-password'); assert browser.find_element(By.CLASS_NAME,'error').is_displayed()

    def student():
        login('student','student',STUDENT_PASS)
        assert browser.current_url.endswith('/dashboard'); assert browser.find_element(By.ID,'student-usn').text
        snap('student-dashboard')

    def forbidden():
        student(); browser.get(BASE+'/admin'); assert 'Forbidden' in browser.page_source

    def admin_login():
        admin(); assert browser.find_element(By.ID,'student-count').is_displayed(); snap('admin-dashboard')

    def add():
        admin(); click('#add-student', '#save-student', '/admin/students/new')
        for name,value in dict(name='QA Student '+suffix,usn=usn,username=username,email=username+'@example.edu',course='CSE',password=pwd,semester=5,attendance=79,marks=72).items(): field(name,value)
        click('#save-student', '#student-count', '/admin'); assert row().is_displayed(); snap('add-student')

    def search():
        admin(); field('search',usn); click('.search button'); assert len(browser.find_elements(By.CSS_SELECTOR,'tr[data-usn]'))==1; assert row().is_displayed()
        field('search','QA Student '+suffix); click('.search button'); assert row().is_displayed()

    def edit():
        admin(); click(f'tr[data-usn="{usn}"] .edit', '#save-student')
        field('attendance',95); field('marks',89); click('#save-student', '#student-count', '/admin')
        wait.until(lambda b: '95%' in b.find_element(By.CSS_SELECTOR,f'tr[data-usn="{usn}"]').text and '89' in b.find_element(By.CSS_SELECTOR,f'tr[data-usn="{usn}"]').text); snap('edit-student')

    def own_account():
        login('student',username,pwd); assert browser.current_url.endswith('/dashboard')
        assert browser.find_element(By.ID,'student-usn').text == usn
        assert browser.find_element(By.ID,'attendance-value').text == '95%'
        assert browser.find_element(By.ID,'marks-value').text == '89 / 100'; snap('new-student-dashboard')

    def delete():
        admin(); click(f'tr[data-usn="{usn}"] .delete', '#confirm-delete'); click('#confirm-delete', '#student-count', '/admin')
        assert not browser.find_elements(By.CSS_SELECTOR,f'tr[data-usn="{usn}"]')
        login('student',username,pwd); assert browser.find_element(By.CLASS_NAME,'error').is_displayed()

    def version():
        browser.get(BASE+'/')
        assert 'v'+health['version'] not in browser.find_element(By.TAG_NAME,'body').text
        assert all(name in browser.find_element(By.TAG_NAME,'body').text for name in ('Akshay Kumar M S','Darshan Nagesh','Dhanush A Kumar'))
        assert health['version']==VERSION, f"Expected {VERSION}; actual {health['version']}"

    try:
        for name,fn in [('Homepage and title',homepage),('Protected routes',guest),('Invalid login rejection',invalid),('Student login',student),('Role isolation',forbidden),('Admin login',admin_login),('Create student',add),('Search by USN and name',search),('Edit attendance and marks',edit),('Individual student login and updated marks',own_account),('Delete student and revoke access',delete),('Expected application version',version)]:
            check(name,fn)
    finally:
        try:
            admin()
            matches=browser.find_elements(By.CSS_SELECTOR,f'tr[data-usn="{usn}"]')
            if matches:
                click(f'tr[data-usn="{usn}"] .delete', '#confirm-delete'); click('#confirm-delete', '#student-count', '/admin')
                assert not browser.find_elements(By.CSS_SELECTOR,f'tr[data-usn="{usn}"]')
        except Exception as exc:
            results.append(dict(name='Disposable student cleanup',passed=False,detail=str(exc)))
        finally:
            browser.quit()
    passed=sum(x['passed'] for x in results)
    print(f'SELENIUM SUMMARY: {passed}/{len(results)} passed')
    (EVIDENCE/'selenium-results.json').write_text(json.dumps(dict(passed=passed,total=len(results),results=results),indent=2),encoding='utf-8')
    return int(passed!=len(results))


if __name__=='__main__':
    sys.exit(main())
