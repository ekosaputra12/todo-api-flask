import pytest
import json
from app import app as flask_app, db, User, Task # <-- TAMBAHKAN 'Task' DI IMPORT

# =======================================================
# BAGIAN 1: SETUP TESTING (FIXTURES)
# (Tidak ada perubahan di bagian ini)
# =======================================================

@pytest.fixture(scope='module')
def app():
    """
    Fixture ini mengatur aplikasi Flask untuk testing.
    'scope="module"' berarti ini hanya dijalankan sekali per file tes.
    """
    
    # --- Ini Kuncinya ---
    # Kita paksa aplikasi untuk menggunakan database yang BERBEDA untuk testing.
    # 'sqlite:///:memory:' berarti database dibuat di RAM, bukan file.
    # Ini super cepat dan bersih (data hilang setelah tes selesai).
    flask_app.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret-key", # Gunakan secret key berbeda untuk tes
        "BCRYPT_LOG_ROUNDS": 4 # Mempercepat hashing password saat tes (default 12)
    })

    # Siapkan konteks aplikasi dan buat semua tabel database (users, tasks)
    with flask_app.app_context(): 
        db.create_all()
    
    # 'yield' memberikan app yang sudah dikonfigurasi ke tes
    yield flask_app
    
    # --- Pembersihan (Teardown) ---
    # Kode setelah 'yield' dijalankan setelah semua tes selesai
    with flask_app.app_context():
        db.session.remove()
        db.drop_all() # Hapus semua tabel database

@pytest.fixture
def client(app):
    """
    Fixture ini membuat 'test client' (Robot Postman kita).
    Ini dijalankan untuk SETIAP FUNGSI TES.
    """
    # 'app.test_client()' adalah "Postman" bawaan Flask
    return app.test_client()

@pytest.fixture(autouse=True)
def init_database(app):
    """
    Fixture ini membersihkan database SEBELUM SETIAP TES.
    'autouse=True' berarti ini otomatis berjalan untuk setiap tes.
    """
    with flask_app.app_context():
        # Hapus semua data dari tabel (tapi jangan hapus tabelnya)
        # Ini memastikan setiap tes dimulai dengan database kosong
        db.session.query(Task).delete() # <-- TAMBAHKAN INI untuk membersihkan tasks
        db.session.query(User).delete()
        db.session.commit()

# =======================================================
# BAGIAN 2: FUNGSI TES (LAMA)
# =======================================================

def test_register_user(client):
    """
    Tes 1: Apakah kita bisa mendaftarkan user baru?
    """
    user_data = {
        "username": "testuser",
        "password": "password123"
    }
    response = client.post('/register', 
                           data=json.dumps(user_data), 
                           content_type='application/json')
    
    assert response.status_code == 201 
    assert "User testuser berhasil terdaftar" in response.get_json()['message'] 
    
    with flask_app.app_context():
        user_in_db = User.query.filter_by(username="testuser").first()
        assert user_in_db is not None
        assert user_in_db.username == "testuser"

# =======================================================
# BAGIAN 3: TES BARU DITAMBAHKAN DI SINI
# =======================================================

def test_login_user(client):
    """
    Tes 2: Apakah user bisa login dengan data yang benar?
    """
    # Langkah 1: Buat user dulu (karena database bersih)
    user_data = {"username": "testlogin", "password": "password123"}
    client.post('/register', data=json.dumps(user_data), content_type='application/json')
    
    # Langkah 2: Coba login dengan user tersebut
    login_data = {"username": "testlogin", "password": "password123"}
    response = client.post('/login', 
                           data=json.dumps(login_data), 
                           content_type='application/json')
    
    # Langkah 3: Periksa hasilnya
    assert response.status_code == 200
    assert 'access_token' in response.get_json() # Pastikan kita dapat token

def test_login_wrong_password(client):
    """
    Tes 3: Apakah server menolak login dengan password salah?
    """
    # Langkah 1: Buat user dulu
    user_data = {"username": "testwrong", "password": "password123"}
    client.post('/register', data=json.dumps(user_data), content_type='application/json')
    
    # Langkah 2: Coba login dengan password SALAH
    login_data = {"username": "testwrong", "password": "PASSWORD_SALAH"}
    response = client.post('/login', 
                           data=json.dumps(login_data), 
                           content_type='application/json')
    
    # Langkah 3: Periksa hasilnya
    assert response.status_code == 401 # 401 Unauthorized (gagal login)
    assert 'error' in response.get_json()
    assert response.get_json()['error'] == 'Username atau password salah'

def test_create_task_with_token(client):
    """
    Tes 4: Apakah user bisa membuat task SETELAH login (menggunakan token)?
    Ini adalah tes alur penuh (full-flow).
    """
    # Langkah 1: Buat user
    user_data = {"username": "taskuser", "password": "password123"}
    client.post('/register', data=json.dumps(user_data), content_type='application/json')
    
    # Langkah 2: Login untuk dapat token
    login_data = {"username": "taskuser", "password": "password123"}
    login_response = client.post('/login', 
                                 data=json.dumps(login_data), 
                                 content_type='application/json')
    
    token = login_response.get_json()['access_token']
    
    # Langkah 3: Buat task baru menggunakan token tersebut
    task_data = {"description": "Tugas testing otomatis"}
    response = client.post('/tasks',
                           data=json.dumps(task_data),
                           content_type='application/json',
                           # Ini cara mengirim "Bearer Token" di 'test_client'
                           headers={'Authorization': f'Bearer {token}'})
    
    # Langkah 4: Periksa hasilnya
    assert response.status_code == 201
    assert "berhasil ditambahkan" in response.get_json()['message']
    
    # Langkah 5 (Penting): Cek di database apakah task-nya ada
    with flask_app.app_context():
        task_in_db = Task.query.filter_by(description="Tugas testing otomatis").first()
        assert task_in_db is not None
        # Asumsi user pertama yg dibuat di tes ini punya ID 1
        # (karena fixture init_database membersihkan database)
        user = User.query.filter_by(username="taskuser").first()
        assert task_in_db.user_id == user.id