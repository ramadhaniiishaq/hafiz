from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_mysqldb import MySQL
import bcrypt
import secrets
from datetime import datetime
import os

app = Flask(__name__)

# Konfigurasi
app.secret_key = secrets.token_hex(16)

# Konfigurasi MySQL
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'db_pelanggaran'
app.config['MYSQL_PORT'] = 3306
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# Fungsi untuk hash password
def hash_password(password):
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

# Fungsi untuk verifikasi password
def check_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

# Decorator untuk cek login
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def siswa_login_required(f):
    def decorated_function(*args, **kwargs):
        if 'siswa_id' not in session:
            flash('Silakan login sebagai siswa terlebih dahulu', 'danger')
            return redirect(url_for('login_siswa'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Halaman Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password'].encode('utf-8')
        
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM admin WHERE username = %s", (username,))
        admin = cur.fetchone()
        cur.close()
        
        if admin and bcrypt.checkpw(password, admin['password'].encode('utf-8')):
            session['user_id'] = admin['id_admin']
            session['username'] = admin['username']
            session['nama_admin'] = admin['nama_admin']
            flash('Login berhasil!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau password salah!', 'danger')
    
    return render_template('login.html')
@app.route('/login_siswa', methods=['GET','POST'])
def login_siswa():
    if request.method == 'POST':

        nis = request.form['nis']
        password = request.form.get('password','').encode('utf-8')

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM siswa WHERE nis=%s",(nis,))
        siswa = cur.fetchone()
        cur.close()

        if siswa:
            if siswa['password'] and bcrypt.checkpw(password, siswa['password'].encode('utf-8')):
                session['siswa_id'] = siswa['id_siswa']
                session['siswa_nama'] = siswa['nama_siswa']
                session['siswa_nis'] = siswa['nis']
                session['siswa_kelas'] = siswa['kelas']
                return redirect(url_for('dashboard_siswa'))

            elif not siswa['password']:
                session['siswa_id'] = siswa['id_siswa']
                session['siswa_nama'] = siswa['nama_siswa']
                session['siswa_nis'] = siswa['nis']
                session['siswa_kelas'] = siswa['kelas']
                return redirect(url_for('dashboard_siswa'))

            else:
                flash('Password salah','danger')

        else:
            flash('NIS tidak ditemukan','danger')

    return render_template('login_siswa.html')
@app.route('/logout_siswa')
def logout_siswa():
    session.clear()
    return redirect(url_for('login_siswa'))
# Halaman Logout
@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout', 'info')
    return redirect(url_for('login'))

# Halaman Register Admin (pertama kali)
@app.route('/register/admin123', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        nama_admin = request.form['nama_admin']
        
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        cur = mysql.connection.cursor()
        cur.execute("INSERT IGNORE INTO admin (username, password, nama_admin) VALUES (%s, %s, %s)",
                   (username, hashed.decode('utf-8'), nama_admin))
        mysql.connection.commit()
        cur.close()
        
        flash('Admin berhasil didaftarkan! Silakan login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

# Dashboard
@app.route('/')
@login_required
def dashboard():
    cur = mysql.connection.cursor()
    
    # Total siswa
    cur.execute("SELECT COUNT(*) as total FROM siswa")
    total_siswa = cur.fetchone()['total']
    
    # Total pelanggaran
    cur.execute("SELECT COUNT(*) as total FROM pelanggaran_siswa")
    total_pelanggaran = cur.fetchone()['total']
    
    # Total poin
    cur.execute("""
        SELECT SUM(jp.poin) as total 
        FROM pelanggaran_siswa ps 
        JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
    """)
    total_poin = cur.fetchone()['total'] or 0
    
    # Top 5 pelanggar
    cur.execute("""
        SELECT s.nama_siswa, s.nis, s.kelas, 
        COUNT(ps.id) as jumlah, 
        COALESCE(SUM(jp.poin),0) as poin
        FROM siswa s
        LEFT JOIN pelanggaran_siswa ps ON s.id_siswa = ps.id_siswa
        LEFT JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        GROUP BY s.id_siswa
        ORDER BY poin DESC
        LIMIT 5
    """)
    top_siswa = cur.fetchall()
    
    cur.close()
    
    return render_template('dashboard.html', 
                         total_siswa=total_siswa,
                         total_pelanggaran=total_pelanggaran,
                         total_poin=total_poin,
                         top_siswa=top_siswa)

# Data Siswa
@app.route('/siswa')
@login_required
def siswa():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT s.*, COUNT(ps.id) as jumlah_pelanggaran, COALESCE(SUM(jp.poin), 0) as total_poin
        FROM siswa s
        LEFT JOIN pelanggaran_siswa ps ON s.id_siswa = ps.id_siswa
        LEFT JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        GROUP BY s.id_siswa
        ORDER BY s.nama_siswa
    """)
    siswa_list = cur.fetchall()
    cur.close()
    return render_template('siswa.html', siswa=siswa_list)

# Tambah Siswa
@app.route('/tambah_siswa', methods=['GET', 'POST'])
@login_required
def tambah_siswa():
    if request.method == 'POST':
        nis = request.form['nis']
        nama = request.form['nama']
        kelas = request.form['kelas']
        email = request.form.get('email')
        password=request.form['password']
        
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO siswa (nis, nama_siswa, kelas, email) VALUES (%s, %s, %s, %s)",
                (nis, nama, kelas, email))
        mysql.connection.commit()
        cur.execute("INSERT INTO siswa (nis, nama_siswa, kelas, email, password) VALUES (%s,%s,%s,%s,%s)",
                    (nis, nama, kelas , email, hashed.decode('utf-8')))
        cur.close()
        
        flash('Siswa berhasil ditambahkan!', 'success')
        return redirect(url_for('siswa'))
    
    return render_template('form_siswa.html', title='Tambah Siswa')

# Edit Siswa
@app.route('/edit_siswa/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_siswa(id):
    cur = mysql.connection.cursor()
    
    if request.method == 'POST':
        nis = request.form['nis']
        nama = request.form['nama']
        kelas = request.form['kelas']
        email = request.form.get('email', '')
        
        cur.execute("UPDATE siswa SET nis=%s, nama_siswa=%s, kelas=%s, email=%s WHERE id_siswa=%s",
                   (nis, nama, kelas, email, id))
        mysql.connection.commit()
        cur.close()
        
        flash('Data siswa berhasil diupdate!', 'success')
        return redirect(url_for('siswa'))
    
    cur.execute("SELECT * FROM siswa WHERE id_siswa = %s", (id,))
    siswa = cur.fetchone()
    cur.close()
    
    return render_template('form_siswa.html', title='Edit Siswa', siswa=siswa)

# Hapus Siswa
@app.route('/hapus_siswa/<int:id>')
@login_required
def hapus_siswa(id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM siswa WHERE id_siswa = %s", (id,))
    mysql.connection.commit()
    cur.close()
    flash('Siswa berhasil dihapus!', 'success')
    return redirect(url_for('siswa'))

# Catat Pelanggaran
@app.route('/tambah_pelanggaran', methods=['GET', 'POST'])
@login_required
def tambah_pelanggaran():
    cur = mysql.connection.cursor()
    
    if request.method == 'POST':
        id_siswa = request.form['id_siswa']
        id_pelanggaran = request.form['id_pelanggaran']
        tanggal = request.form['tanggal']
        keterangan = request.form.get('keterangan', '')
        
        cur.execute("""
            INSERT INTO pelanggaran_siswa (id_siswa, id_pelanggaran, tanggal, keterangan)
            VALUES (%s, %s, %s, %s)
        """, (id_siswa, id_pelanggaran, tanggal, keterangan))
        mysql.connection.commit()
        
        flash('Pelanggaran berhasil dicatat!', 'success')
        return redirect(url_for('laporan'))
    
    cur.execute("SELECT id_siswa, nama_siswa, nis FROM siswa ORDER BY nama_siswa")
    siswa_list = cur.fetchall()
    
    cur.execute("SELECT id_pelanggaran, nama_pelanggaran, poin FROM jenis_pelanggaran ORDER BY poin")
    pelanggaran_list = cur.fetchall()
    
    cur.close()
    
    return render_template('tambah_pelanggaran.html', 
                         siswa=siswa_list, 
                         pelanggaran=pelanggaran_list,
                         today=datetime.now().strftime('%Y-%m-%d'))

# Laporan
@app.route('/laporan')
@login_required
def laporan():
    cur = mysql.connection.cursor()
    
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    query = """
        SELECT ps.*, s.nama_siswa, s.nis, s.kelas, jp.nama_pelanggaran, jp.poin
        FROM pelanggaran_siswa ps
        JOIN siswa s ON ps.id_siswa = s.id_siswa
        JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        WHERE 1=1
    """
    params = []
    
    if start_date:
        query += " AND ps.tanggal >= %s"
        params.append(start_date)
    if end_date:
        query += " AND ps.tanggal <= %s"
        params.append(end_date)
    
    query += " ORDER BY ps.tanggal DESC"
    
    cur.execute(query, params)
    pelanggaran = cur.fetchall()
    
    cur.execute("""
        SELECT s.nama_siswa, s.nis, s.kelas, COUNT(ps.id) as jumlah, COALESCE(SUM(jp.poin), 0) as poin
        FROM siswa s
        LEFT JOIN pelanggaran_siswa ps ON s.id_siswa = ps.id_siswa
        LEFT JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        GROUP BY s.id_siswa
        HAVING jumlah > 0
        ORDER BY poin DESC
    """)
    statistik = cur.fetchall()
    
    cur.close()
    
    return render_template('laporan.html', 
                         pelanggaran=pelanggaran,
                         statistik=statistik,
                         start_date=start_date,
                         end_date=end_date)
@app.route('/dashboard/siswa')
@siswa_login_required
def dashboard_siswa():
    siswa_id = session['siswa_id']
    
    cur = mysql.connection.cursor()
    
    # Ambil semua pelanggaran siswa
    cur.execute("""
        SELECT ps.tanggal, jp.nama_pelanggaran, jp.poin, ps.keterangan
        FROM pelanggaran_siswa ps
        JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        WHERE ps.id_siswa = %s
        ORDER BY ps.tanggal DESC
    """, (siswa_id,))
    pelanggaran = cur.fetchall()
    
    # Hitung total poin
    cur.execute("""
        SELECT SUM(jp.poin) as total
        FROM pelanggaran_siswa ps
        JOIN jenis_pelanggaran jp ON ps.id_pelanggaran = jp.id_pelanggaran
        WHERE ps.id_siswa = %s
    """, (siswa_id,))
    total_poin = cur.fetchone()['total'] or 0
    
    # Hitung jumlah pelanggaran
    jumlah_pelanggaran = len(pelanggaran)
    
    cur.close()
    
    # Tentukan status
    if total_poin == 0:
        status = 'Baik'
        status_color = 'success'
    elif total_poin <= 30:
        status = 'Perhatian'
        status_color = 'warning'
    elif total_poin <= 60:
        status = 'Waspada'
        status_color = 'danger'
    else:
        status = 'Kritis'
        status_color = 'danger'
    
    return render_template('siswa_dashboard.html',
                         siswa=session,
                         pelanggaran=pelanggaran,
                         total_poin=total_poin,
                         jumlah_pelanggaran=jumlah_pelanggaran,
                         status=status,
                         status_color=status_color)

@app.route('/jenis_pelanggaran')
@login_required
def jenis_pelanggaran():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM jenis_pelanggaran ORDER BY poin DESC")
    pelanggaran = cur.fetchall()
    cur.close()
    return render_template('jenis_pelanggaran.html', pelanggaran=pelanggaran)

@app.route('/tambah_jenis_pelanggaran', methods=['GET', 'POST'])
@login_required
def tambah_jenis_pelanggaran():
    if request.method == 'POST':
        nama_pelanggaran = request.form['nama_pelanggaran'].strip()
        poin = int(request.form['poin'])
        
        if not nama_pelanggaran:
            flash('Nama pelanggaran harus diisi!', 'danger')
            return render_template('tambah_jenis_pelanggaran.html')
        
        try:
            cur = mysql.connection.cursor()
            cur.execute("""
                INSERT INTO jenis_pelanggaran (nama_pelanggaran, poin) 
                VALUES (%s, %s)
            """, (nama_pelanggaran, poin))
            mysql.connection.commit()
            cur.close()
            
            flash('Jenis pelanggaran berhasil ditambahkan!', 'success')
            return redirect(url_for('jenis_pelanggaran'))
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('tambah_jenis_pelanggaran.html')

@app.route('/edit_jenis_pelanggaran/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_jenis_pelanggaran(id):
    cur = mysql.connection.cursor()
    
    if request.method == 'POST':
        nama_pelanggaran = request.form['nama_pelanggaran'].strip()
        poin = int(request.form['poin'])
        
        try:
            cur.execute("""
                UPDATE jenis_pelanggaran 
                SET nama_pelanggaran=%s, poin=%s 
                WHERE id_pelanggaran=%s
            """, (nama_pelanggaran, poin, id))
            mysql.connection.commit()
            flash('Jenis pelanggaran berhasil diupdate!', 'success')
            return redirect(url_for('jenis_pelanggaran'))
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    cur.execute("SELECT * FROM jenis_pelanggaran WHERE id_pelanggaran = %s", (id,))
    pelanggaran = cur.fetchone()
    cur.close()
    
    return render_template('edit_jenis_pelanggaran.html', pelanggaran=pelanggaran)

@app.route('/hapus_jenis_pelanggaran/<int:id>')
@login_required
def hapus_jenis_pelanggaran(id):
    cur = mysql.connection.cursor()
    try:
        # Cek apakah ada pelanggaran siswa yang menggunakan jenis ini
        cur.execute("SELECT COUNT(*) as total FROM pelanggaran_siswa WHERE id_pelanggaran = %s", (id,))
        count = cur.fetchone()['total']
        
        if count > 0:
            flash(f'Tidak dapat menghapus! Jenis pelanggaran ini sudah digunakan oleh {count} pelanggaran siswa.', 'danger')
        else:
            cur.execute("DELETE FROM jenis_pelanggaran WHERE id_pelanggaran = %s", (id,))
            mysql.connection.commit()
            flash('Jenis pelanggaran berhasil dihapus!', 'success')
    except Exception as e:
        mysql.connection.rollback()
        flash(f'Error: {str(e)}', 'danger')
    finally:
        cur.close()
    
    return redirect(url_for('jenis_pelanggaran'))
if __name__ == '__main__':
    app.run(debug=True)