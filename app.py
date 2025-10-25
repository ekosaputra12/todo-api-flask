# app.py
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy_serializer import SerializerMixin
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
import os

# =======================================================
# BAGIAN 1: KONFIGURASI APLIKASI
# =======================================================

basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
# Konfigurasi database SQLite
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# =======================================================
# BAGIAN 2: KONFIGURASI LIBRARY BARU (JWT & BCRYPT)
# =======================================================

app.config['JWT_SECRET_KEY'] = 'kunci-rahasia-super-aman-dan-sulit-ditebak'

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# =======================================================
# BAGIAN 3: MODEL DATABASE (User dan Task)
# =======================================================

class User(db.Model):
    """Mewakili tabel 'users' di database."""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    
    tasks = db.relationship('Task', backref='owner', lazy=True)

    def set_password(self, password):
        """Membuat hash password."""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        """Memeriksa hash password."""
        return bcrypt.check_password_hash(self.password_hash, password)

class Task(db.Model, SerializerMixin):
    """Mewakili tabel 'tasks' di database."""
    __tablename__ = 'tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(200), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    serialize_rules = ('-owner',) 

# =======================================================
# BAGIAN 4: ENDPOINT AUTENTIKASI BARU
# =======================================================

@app.route('/register', methods=['POST'])
def register():
    """Endpoint untuk mendaftarkan user baru."""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')

        if not username or not password:
            return jsonify({'error': 'Username dan password diperlukan'}), 400

        if User.query.filter_by(username=username).first():
            return jsonify({'error': 'Username sudah digunakan'}), 409

        new_user = User(username=username)
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({'message': f'User {username} berhasil terdaftar'}), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal mendaftar: {str(e)}'}), 500

@app.route('/login', methods=['POST'])
def login():
    """Endpoint untuk login dan mendapatkan token JWT."""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')

        if not username or not password:
            return jsonify({'error': 'Username dan password diperlukan'}), 400

        user = User.query.filter_by(username=username).first()

        if user is None or not user.check_password(password):
            return jsonify({'error': 'Username atau password salah'}), 401

        # PERBAIKAN: Ubah user.id (Integer) menjadi String
        access_token = create_access_token(identity=str(user.id))
        
        return jsonify(access_token=access_token)
        
    except Exception as e:
        return jsonify({'error': f'Gagal login: {str(e)}'}), 500

# =======================================================
# BAGIAN 5: ENDPOINT TASKS (SEKARANG DIAMANKAN)
# =======================================================

@app.route('/tasks', methods=['GET'])
@jwt_required()
def get_tasks():
    """Endpoint untuk MELIHAT semua tugas (hanya milik user yang login)."""
    # PERBAIKAN: Ambil ID sebagai string, lalu ubah ke integer
    current_user_id_str = get_jwt_identity()
    current_user_id = int(current_user_id_str)
    
    tasks = Task.query.filter_by(user_id=current_user_id).all()
    
    tasks_as_dict = [task.to_dict(rules=('-owner.tasks',)) for task in tasks]
    return jsonify(tasks_as_dict)

@app.route('/tasks', methods=['POST'])
@jwt_required()
def add_new_task():
    """Endpoint untuk MENAMBAH tugas baru (untuk user yang login)."""
    # PERBAIKAN: Ambil ID sebagai string, lalu ubah ke integer
    current_user_id_str = get_jwt_identity()
    current_user_id = int(current_user_id_str)
    
    try:
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        new_task = Task(description=data['description'], user_id=current_user_id)
        
        db.session.add(new_task)
        db.session.commit()
        
        return jsonify({'message': f'Tugas "{new_task.description}" berhasil ditambahkan'}), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses request: {str(e)}'}), 500

@app.route('/tasks/<int:task_id>', methods=['PUT'])
@jwt_required()
def update_task_endpoint(task_id):
    """Endpoint untuk MENGUBAH sebuah tugas (hanya milik user)."""
    # PERBAIKAN: Ambil ID sebagai string, lalu ubah ke integer
    current_user_id_str = get_jwt_identity()
    current_user_id = int(current_user_id_str)
    
    try:
        task_to_update = Task.query.filter_by(id=task_id, user_id=current_user_id).first()
        
        if task_to_update is None:
            return jsonify({'error': 'Tugas tidak ditemukan atau bukan milik Anda'}), 404
            
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        task_to_update.description = data['description']
        db.session.commit()
        
        return jsonify({'message': f'Tugas dengan ID {task_id} berhasil diupdate'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses request: {str(e)}'}), 500

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
@jwt_required()
def delete_task_endpoint(task_id):
    """Endpoint untuk MENGHAPUS sebuah tugas (hanya milik user)."""
    # PERBAIKAN: Ambil ID sebagai string, lalu ubah ke integer
    current_user_id_str = get_jwt_identity()
    current_user_id = int(current_user_id_str)
    
    try:
        task_to_delete = Task.query.filter_by(id=task_id, user_id=current_user_id).first()
        
        if task_to_delete is None:
            return jsonify({'error': 'Tugas tidak ditemukan atau bukan milik Anda'}), 404
            
        db.session.delete(task_to_delete)
        db.session.commit()
        
        return jsonify({'message': f'Tugas dengan ID {task_id} berhasil dihapus'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses request: {str(e)}'}), 500

# =======================================================
# BAGIAN 6: INISIALISASI DB & MENJALANKAN SERVER
# =======================================================

# Perintah ini akan membuat tabel 'users' DAN 'tasks'
# Kita letakkan di luar 'if' agar Render bisa menjalankannya
with app.app_context():
    db.create_all()

# Blok 'if' ini sekarang HANYA untuk menjalankan server LOKAL (python app.py)
# Gunicorn dan Waitress tidak akan menjalankan ini.
if __name__ == '__main__':
    app.run(debug=True)
