import sqlite3
import tempfile
import unittest
from pathlib import Path
from app.store import Store, verify_password


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'portal.sqlite3'
        self.store = Store(self.path)
        self.store.initialize('admin123','demo123')
        self.values = dict(username='newuser', password='newpass123', name='New Student', usn='NEW001', email='new@example.edu', course='CSE', semester=5, attendance=79, marks=72)

    def test_seeds_hash_and_roles(self):
        self.assertEqual(len(self.store.students()),3)
        admin=self.store.account('ADMIN')
        self.assertEqual(admin['role'],'admin')
        self.assertNotEqual(admin['password_hash'],'admin123')
        self.assertTrue(verify_password('admin123',admin['password_hash']))
        self.assertFalse(verify_password('wrong',admin['password_hash']))

    def test_crud_search_and_persistence(self):
        uid=self.store.save_student(self.values)
        self.assertEqual(self.store.students('NEW001')[0]['id'],uid)
        self.assertEqual(self.store.students('new student')[0]['id'],uid)
        self.values.update(attendance=95,marks=89,password='')
        self.store.save_student(self.values,uid)
        other=Store(self.path);other.initialize('admin123','demo123')
        self.assertEqual(other.by_id(uid)['attendance'],95)
        self.assertEqual(other.by_id(uid)['marks'],89)
        self.assertTrue(verify_password('newpass123',other.by_id(uid)['password_hash']))
        self.assertTrue(other.delete_student(uid))
        self.assertIsNone(self.store.account('newuser'))

    def test_duplicate_and_database_bounds(self):
        self.store.save_student(self.values)
        with self.assertRaises(sqlite3.IntegrityError): self.store.save_student(dict(self.values,username='NEWUSER',usn='NEW002'))
        with self.assertRaises(sqlite3.IntegrityError): self.store.save_student(dict(self.values,username='unique',usn='new001'))
        with self.assertRaises(sqlite3.IntegrityError): self.store.save_student(dict(self.values,username='unique',usn='NEW002',marks=101))
        self.assertEqual(len(self.store.students()),4)

    def test_no_reseed_and_admin_not_deletable(self):
        self.assertFalse(self.store.delete_student(self.store.account('admin')['id']))
        self.store.delete_student(self.store.account('student')['id'])
        self.store.initialize('admin123','demo123')
        self.assertIsNone(self.store.account('student'))

    def test_password_change_and_environment_isolation(self):
        uid=self.store.save_student(self.values)
        self.store.save_student(dict(self.values,password='changed123'),uid)
        self.assertTrue(verify_password('changed123',self.store.by_id(uid)['password_hash']))
        self.assertFalse(verify_password('newpass123',self.store.by_id(uid)['password_hash']))
        staging=Store(Path(self.tmp.name)/'staging.sqlite3');staging.initialize('admin123','demo123')
        self.assertIsNone(staging.account('newuser'))

if __name__=='__main__': unittest.main()
