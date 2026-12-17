"""Flask integration tests: use temporary database, never production."""
import re
import tempfile
import unittest
from pathlib import Path
from app.app import create_app


class PortalTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'portal.sqlite3'
        self.app=create_app({'TESTING':True,'DATABASE':str(self.path),'SECRET_KEY':'temporary-unit-test-key'})
        self.client=self.app.test_client()
        self.store=self.app.extensions['portal_store']

    def post(self,url,data,client=None,follow=True):
        client=client or self.client
        page=client.get('/dashboard' if url=='/logout' else url)
        token=re.search(r'name="csrf_token" value="([^"]+)"',page.get_data(as_text=True)).group(1)
        return client.post(url,data=dict(data,csrf_token=token),follow_redirects=follow)

    def login(self,role='admin',user='admin',password='admin123',client=None):
        return self.post('/login?role='+role,dict(username=user,password=password),client)

    def record(self,**changes):
        data=dict(username='newuser',password='newpass123',name='New Student',usn='NEW001',email='new@example.edu',course='CSE',semester='5',attendance='80',marks='76')
        data.update(changes);return data

    def test_health_and_headers(self):
        r=self.client.get('/health');self.assertEqual(r.json['database'],'healthy');self.assertEqual(r.headers['X-Frame-Options'],'DENY')
        html=self.client.get('/').get_data(as_text=True)
        for name,usn in [('Akshay Kumar M S','4TV24CS014'),('Darshan Nagesh','4TV24CS041'),('Dhanush A Kumar','4TV24CS044')]:
            self.assertIn(name,html);self.assertIn(usn,html)
        self.assertNotIn('v'+r.json['version'],html)
        self.assertNotIn('v'+r.json['version'],self.client.get('/login').get_data(as_text=True))

    def test_auth_role_and_csrf(self):
        self.assertEqual(self.client.get('/admin').status_code,302)
        self.assertEqual(self.client.post('/login',data={}).status_code,400)
        self.assertIn(b'Invalid username',self.login('student','student','bad').data)
        self.assertIn(b'Invalid username',self.login('admin','student','demo123').data)
        self.assertIn(b'Welcome, Akshay',self.login('student','student','demo123').data)
        self.assertEqual(self.client.get('/admin').status_code,403)
        self.assertEqual(self.client.post('/admin/students/new',data={}).status_code,400)
        self.assertIn(b'One connected portal',self.post('/logout',{}).data)
        self.assertEqual(self.client.get('/dashboard').status_code,302)

    def test_admin_crud_and_student_isolation(self):
        self.assertIn(b'Student management',self.login().data)
        self.assertIn(b'Student added successfully',self.post('/admin/students/new',self.record()).data)
        uid=self.store.account('newuser')['id']
        self.assertIn(b'NEW001',self.client.get('/admin?q=new001').data)
        self.assertNotIn(b'DEMO001',self.client.get('/admin?q=new001').data)
        self.assertIn(b'Student updated',self.post(f'/admin/students/{uid}/edit',self.record(password='',attendance='95',marks='89')).data)
        student=self.app.test_client();r=self.login('student','newuser','newpass123',student)
        self.assertIn(b'95%',r.data);self.assertIn(b'89 / 100',r.data);self.assertNotIn(b'DEMO001',r.data)
        self.assertEqual(student.get(f'/admin/students/{uid}/edit').status_code,403)
        self.assertEqual(self.client.get(f'/admin/students/{uid}/delete').status_code,200)
        self.assertIsNotNone(self.store.by_id(uid))
        self.assertIn(b'Student deleted',self.post(f'/admin/students/{uid}/delete',{}).data)
        self.assertEqual(student.get('/dashboard').status_code,302)
        self.assertIn(b'Invalid username',self.login('student','newuser','newpass123',student).data)

    def test_validation_and_duplicate(self):
        self.login()
        for invalid in [dict(marks='NaN'),dict(attendance='101'),dict(semester='9'),dict(password='short')]:
            self.assertEqual(self.post('/admin/students/new',self.record(**invalid)).status_code,200)
            self.assertIsNone(self.store.account('newuser'))
        self.post('/admin/students/new',self.record())
        self.assertIn(b'already exists',self.post('/admin/students/new',self.record()).data)
        self.assertEqual(len(self.store.students()),4)

    def test_persistence_and_xss(self):
        self.login();self.post('/admin/students/new',self.record(name='<script>alert(1)</script>'))
        self.assertIn(b'&lt;script&gt;',self.client.get('/admin').data)
        reopened=create_app({'TESTING':True,'DATABASE':str(self.path),'SECRET_KEY':'temporary-unit-test-key'})
        self.assertIsNotNone(reopened.extensions['portal_store'].account('newuser'))

if __name__=='__main__':unittest.main()
