from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from functools import wraps
from pathlib import Path
import hmac
import math
import os
import re
import secrets
import sqlite3
try:
    from .store import Store, verify_password
except ImportError:
    from store import Store, verify_password

VERSION = os.environ.get('APP_VERSION', '2.0.0')
ENVIRONMENT = os.environ.get('DEPLOYMENT_ENV', 'local').lower()


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(DATABASE=os.environ.get('PORTAL_DB', str(Path(__file__).resolve().parents[1]/'data'/'portal.sqlite3')),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE') == '1', MAX_CONTENT_LENGTH=64*1024)
    if config:
        app.config.update(config)
    store = Store(app.config['DATABASE'])
    store.initialize(os.environ.get('DEMO_ADMIN_PASSWORD', 'admin123'), os.environ.get('DEMO_PASSWORD', 'demo123'))
    if not app.config.get('SECRET_KEY'):
        keyfile = store.path.with_suffix('.key')
        if os.environ.get('PORTAL_SECRET'):
            app.config['SECRET_KEY'] = os.environ['PORTAL_SECRET']
        else:
            try:
                fd = os.open(keyfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'w') as key:
                    key.write(secrets.token_hex(32))
            except FileExistsError:
                pass
            app.config['SECRET_KEY'] = keyfile.read_text().strip()
    app.extensions['portal_store'] = store

    @app.before_request
    def prepare():
        g.user = store.by_id(session['uid']) if 'uid' in session else None
        if 'uid' in session and g.user is None:
            session.clear()
        if request.method == 'POST':
            token = session.get('csrf', '')
            if not token or not hmac.compare_digest(token.encode(), request.form.get('csrf_token', '').encode()):
                abort(400, 'Invalid form token. Reload the page and try again.')

    def csrf_token():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    @app.context_processor
    def common():
        return dict(version=VERSION, environment=ENVIRONMENT, csrf_token=csrf_token)

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

    def require(role):
        def decorator(fn):
            @wraps(fn)
            def wrapped(*args, **kwargs):
                if not g.user:
                    return redirect(url_for('login', role=role))
                if g.user['role'] != role:
                    abort(403)
                return fn(*args, **kwargs)
            return wrapped
        return decorator

    @app.get('/')
    def home():
        return render_template('index.html')

    @app.route('/login', methods=['GET','POST'])
    def login():
        role = request.args.get('role', 'student')
        if role not in ('student','admin'):
            abort(400)
        error = None
        if request.method == 'POST':
            username = request.form.get('username','').strip()
            password = request.form.get('password','')
            user = store.account(username) if 0 < len(username) <= 64 and len(password) <= 128 else None
            if user and user['role'] == role and verify_password(password, user['password_hash']):
                session.clear()
                session['uid'] = user['id']
                return redirect(url_for('admin' if role == 'admin' else 'dashboard'))
            session.clear()
            error = 'Invalid username or password.'
        return render_template('login.html', role=role, error=error)

    @app.get('/dashboard')
    @require('student')
    def dashboard():
        return render_template('dashboard.html', student=g.user)

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('home'))

    @app.get('/admin')
    @require('admin')
    def admin():
        query = request.args.get('q','').strip()[:100]
        rows = store.students(query)
        all_rows = store.students()
        return render_template('admin.html', students=rows, query=query, total=len(all_rows),
                               average=round(sum(x['attendance'] for x in all_rows)/len(all_rows),1) if all_rows else 0,
                               marks=round(sum(x['marks'] for x in all_rows)/len(all_rows),1) if all_rows else 0)

    def get_student(uid):
        row = store.by_id(uid)
        if row is None or row['role'] != 'student':
            abort(404)
        return dict(row)

    def student_form(uid=None):
        row = get_student(uid) if uid is not None else dict(semester=5,attendance=0,marks=0,course='Computer Science and Engineering')
        error = None
        if request.method == 'POST':
            values = {field: request.form.get(field,'').strip() for field in ('username','name','usn','email','course','semester','attendance','marks')}
            values['password'] = request.form.get('password','')
            row.update({k:v for k,v in values.items() if k != 'password'})
            try:
                if not re.fullmatch(r'[A-Za-z0-9_.-]{3,64}',values['username']):
                    raise ValueError('Username must be 3–64 letters, numbers, dots, underscores or hyphens.')
                if not 1 <= len(values['name']) <= 100 or not 1 <= len(values['course']) <= 100:
                    raise ValueError('Name and course are required (maximum 100 characters).')
                if not re.fullmatch(r'[A-Za-z0-9-]{3,32}',values['usn']):
                    raise ValueError('USN must be 3–32 letters, numbers or hyphens.')
                values['usn'] = values['usn'].upper()
                if values['email'] and (len(values['email']) > 120 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',values['email'])):
                    raise ValueError('Enter a valid email address.')
                if (uid is None or values['password']) and not 8 <= len(values['password']) <= 128:
                    raise ValueError('Password must contain 8–128 characters.')
                try:
                    values['semester'] = int(values['semester'])
                    for field in ('attendance','marks'):
                        values[field] = float(values[field])
                        if not math.isfinite(values[field]) or not 0 <= values[field] <= 100:
                            raise ValueError()
                    if not 1 <= values['semester'] <= 8:
                        raise ValueError()
                except ValueError:
                    raise ValueError('Semester must be 1–8; attendance and marks must be 0–100.')
                store.save_student(values, uid)
                flash('Student updated.' if uid is not None else 'Student added successfully.', 'success')
                return redirect(url_for('admin'))
            except sqlite3.IntegrityError:
                error = 'Username or USN already exists.'
            except ValueError as exc:
                error = str(exc)
        return render_template('student_form.html', student=row, edit=uid is not None, error=error)

    @app.route('/admin/students/new', methods=['GET','POST'])
    @require('admin')
    def add_student():
        return student_form()

    @app.route('/admin/students/<int:uid>/edit', methods=['GET','POST'])
    @require('admin')
    def edit_student(uid):
        return student_form(uid)

    @app.route('/admin/students/<int:uid>/delete', methods=['GET','POST'])
    @require('admin')
    def delete_student(uid):
        student = get_student(uid)
        if request.method == 'POST':
            store.delete_student(uid)
            flash('Student deleted.', 'success')
            return redirect(url_for('admin'))
        return render_template('delete.html', student=student)

    @app.get('/health')
    def health():
        try:
            with store.connect() as db:
                db.execute('SELECT count(*) FROM accounts').fetchone()
        except sqlite3.Error:
            return jsonify(status='unhealthy', service='student-academic-portal', version=VERSION, environment=ENVIRONMENT), 503
        return jsonify(status='healthy', service='student-academic-portal', version=VERSION, environment=ENVIRONMENT, database='healthy')

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def error_page(error):
        return render_template('error.html', error=error), error.code

    return app


if __name__ == '__main__':
    create_app().run(host='0.0.0.0', port=int(os.environ.get('PORT','5000')))
