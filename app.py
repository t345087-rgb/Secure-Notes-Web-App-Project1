from flask import Flask, render_template, request, redirect, url_for, session, abort
from flask_bcrypt import Bcrypt
import sqlite3
import time

app = Flask(__name__)
app.secret_key = 'khoa_bi_mat_sieu_cap_project_1_att'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

bcrypt = Bcrypt(app)

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            failed_attempts INTEGER DEFAULT 0,
            lock_until REAL DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
def home():
    notes = []
    if 'user_id' in session:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, content FROM notes WHERE user_id = ?", (session['user_id'],))
        notes = cursor.fetchall()
        conn.close()
    return render_template('index.html', username=session.get('username'), role=session.get('role'), notes=notes)

@app.route('/add_note', methods=['POST'])
def add_note():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    content = request.form['content'].strip()
    if content:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO notes (user_id, content) VALUES (?, ?)", (session['user_id'], content))
        conn.commit()
        conn.close()
    return redirect(url_for('home'))

@app.route('/delete_note/<int:note_id>')
def delete_note(note_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    # Chống lỗi IDOR: Chỉ xóa khi note_id thuộc đúng user_id đang đăng nhập
    cursor.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('home'))

# TRANG QUẢN TRỊ PHÂN QUYỀN (RBAC)
@app.route('/admin')
def admin_panel():
    # Chặn người dùng chưa đăng nhập hoặc không có quyền admin
    if 'user_id' not in session or session.get('role') != 'admin':
        abort(403)  # Trả về lỗi 403 Forbidden
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password, role, failed_attempts FROM users")
    users = cursor.fetchall()
    conn.close()
    return render_template('admin.html', users=users)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        raw_password = request.form['password']
        hashed_pw = bcrypt.generate_password_hash(raw_password).decode('utf-8')
        role = 'admin' if username.lower() == 'admin' else 'user'

        try:
            conn = sqlite3.connect('database.db')
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                           (username, hashed_pw, role))
            conn.commit()
            conn.close()
            return render_template('login.html', success="Đăng ký thành công! Mật khẩu đã được mã hóa Bcrypt.")
        except sqlite3.IntegrityError:
            return render_template('register.html', error="Tên đăng nhập này đã tồn tại!")

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, password, role, failed_attempts, lock_until FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()

        if user:
            user_id, db_user, db_pw, role, failed_attempts, lock_until = user
            current_time = time.time()

            if current_time < lock_until:
                remaining = int(lock_until - current_time)
                conn.close()
                return render_template('login.html', error=f"Tài khoản tạm khóa do nhập sai nhiều lần! Thử lại sau {remaining} giây.")

            if bcrypt.check_password_hash(db_pw, password):
                cursor.execute("UPDATE users SET failed_attempts = 0, lock_until = 0 WHERE id = ?", (user_id,))
                conn.commit()
                conn.close()
                session['user_id'] = user_id
                session['username'] = db_user
                session['role'] = role
                return redirect(url_for('home'))
            else:
                failed_attempts += 1
                if failed_attempts >= 5:
                    lock_time = current_time + 60
                    cursor.execute("UPDATE users SET failed_attempts = ?, lock_until = ? WHERE id = ?", (failed_attempts, lock_time, user_id))
                    conn.commit()
                    conn.close()
                    return render_template('login.html', error="Bạn đã nhập sai 5 lần! Tài khoản bị khóa trong 60 giây để chống Brute-force.")
                else:
                    cursor.execute("UPDATE users SET failed_attempts = ? WHERE id = ?", (failed_attempts, user_id))
                    conn.commit()
                    conn.close()
                    return render_template('login.html', error=f"Sai tên đăng nhập hoặc mật khẩu! (Cảnh báo: Sai {failed_attempts}/5 lần)")
        
        conn.close()
        return render_template('login.html', error="Sai tên đăng nhập hoặc mật khẩu!")

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)