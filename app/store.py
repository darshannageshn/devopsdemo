"""SQLite data access; no external database or dependencies."""
import hashlib
import hmac
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600_000).hex()
    return f'{salt}${digest}'


def verify_password(password, encoded):
    try:
        salt, digest = encoded.split('$', 1)
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600_000).hex()
        return hmac.compare_digest(actual, digest)
    except (ValueError, AttributeError):
        return False


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self, admin_password, student_password):
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','student')),
                    name TEXT NOT NULL,
                    usn TEXT COLLATE NOCASE UNIQUE,
                    email TEXT NOT NULL DEFAULT '',
                    course TEXT NOT NULL DEFAULT '',
                    semester INTEGER NOT NULL DEFAULT 1 CHECK(semester BETWEEN 1 AND 8),
                    attendance REAL NOT NULL DEFAULT 0 CHECK(attendance BETWEEN 0 AND 100),
                    marks REAL NOT NULL DEFAULT 0 CHECK(marks BETWEEN 0 AND 100)
                );
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            ''')
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
                db.execute("INSERT INTO accounts(username,password_hash,role,name) VALUES(?,?,'admin',?)",
                           ('admin', hash_password(admin_password), 'Akshay'))
                for user, name, usn, attendance, marks in [
                    ('student', 'Akshay', 'DEMO001', 92, 88),
                    ('student2', 'Demo Student Two', 'DEMO002', 78, 74),
                    ('student3', 'Demo Student Three', 'DEMO003', 85, 81),
                ]:
                    db.execute('''INSERT INTO accounts(username,password_hash,role,name,usn,email,course,semester,attendance,marks)
                        VALUES(?,?,'student',?,?,?,'Computer Science and Engineering',5,?,?)''',
                        (user, hash_password(student_password), name, usn, user+'@example.edu', attendance, marks))
                db.execute("INSERT INTO metadata VALUES('seeded','1')")

    def account(self, username):
        with self.connect() as db:
            return db.execute('SELECT * FROM accounts WHERE username=?', (username,)).fetchone()

    def by_id(self, uid):
        with self.connect() as db:
            return db.execute('SELECT * FROM accounts WHERE id=?', (uid,)).fetchone()

    def students(self, query=''):
        with self.connect() as db:
            return db.execute("SELECT * FROM accounts WHERE role='student' AND (instr(lower(name),lower(?))>0 OR instr(lower(usn),lower(?))>0) ORDER BY name,id", (query,query)).fetchall()

    def save_student(self, values, uid=None):
        fields = ['username','name','usn','email','course','semester','attendance','marks']
        args = [values[f] for f in fields]
        if values.get('password'):
            fields.append('password_hash')
            args.append(hash_password(values['password']))
        with self.connect() as db:
            if uid is None:
                if 'password_hash' not in fields:
                    raise ValueError('Password required')
                cur = db.execute(f"INSERT INTO accounts(role,{','.join(fields)}) VALUES('student',{','.join('?' for _ in fields)})", args)
                return cur.lastrowid
            cur = db.execute(f"UPDATE accounts SET {','.join(f+'=?' for f in fields)} WHERE id=? AND role='student'", args+[uid])
            if cur.rowcount != 1:
                raise LookupError('Student not found')
            return uid

    def delete_student(self, uid):
        with self.connect() as db:
            return db.execute("DELETE FROM accounts WHERE id=? AND role='student'", (uid,)).rowcount == 1
