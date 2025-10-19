# app.py
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy_serializer import SerializerMixin
import os

# =======================================================
# BAGIAN 1: KONFIGURASI APLIKASI DAN DATABASE
# =======================================================

# Dapatkan path absolut dari folder saat ini
basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
# Konfigurasi database SQLite, disimpan di file 'database.db'
# di dalam folder proyek
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Inisialisasi objek SQLAlchemy (ORM)
db = SQLAlchemy(app)

# =======================================================
# BAGIAN 2: MODEL DATABASE (MENGGANTIKAN CLASS 'Task' LAMA)
# =======================================================

# SerializerMixin membantu kita mengubah data model ke JSON
class Task(db.Model, SerializerMixin):
    """
    Mewakili tabel 'tasks' di database.
    db.Model adalah class dasar dari SQLAlchemy.
    """
    __tablename__ = 'tasks'
    
    # Mendefinisikan kolom-kolom tabel
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(200), nullable=False)

    # __init__ tidak diperlukan lagi, SQLAlchemy menanganinya.
    
    # Beri tahu serializer kolom mana yang boleh diubah ke JSON
    serialize_rules = ('-id',) # Kita akan tampilkan ID secara manual jika perlu

# =======================================================
# BAGIAN 3: ENDPOINT API (URL)
# Logika dipindahkan dari class TodoList lama ke sini.
# =======================================================

@app.route('/tasks', methods=['GET'])
def get_tasks():
    """Endpoint untuk MELIHAT semua tugas."""
    # Versi ORM dari: "SELECT * FROM tasks"
    all_tasks = Task.query.all()
    
    # Gunakan SerializerMixin (.to_dict()) untuk mengubah list objek Task
    # menjadi list dictionary Python
    tasks_as_dict = [task.to_dict(rules=('-id',)) for task in all_tasks]
    
    # Ubah ID secara manual (karena serializer kita mengabaikannya)
    for i, task_obj in enumerate(all_tasks):
        tasks_as_dict[i]['id'] = task_obj.id
        
    return jsonify(tasks_as_dict)

@app.route('/tasks', methods=['POST'])
def add_new_task():
    """Endpoint untuk MENAMBAH tugas baru."""
    try:
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        # Buat objek Task baru
        new_task = Task(description=data['description'])
        
        # Versi ORM dari: "INSERT INTO ..."
        db.session.add(new_task)
        db.session.commit()
        
        return jsonify({'message': f'Tugas "{new_task.description}" berhasil ditambahkan'}), 201
        
    except Exception as e:
        db.session.rollback() # Batalkan perubahan jika terjadi error
        print(f"Terjadi error saat POST: {e}")
        return jsonify({'error': 'Gagal memproses request.'}), 500

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task_endpoint(task_id):
    """Endpoint untuk MENGUBAH sebuah tugas berdasarkan ID."""
    try:
        # Versi ORM dari: "SELECT * FROM tasks WHERE id = ?"
        task_to_update = db.session.get(Task, task_id)
        
        if task_to_update is None:
            return jsonify({'error': 'Tugas tidak ditemukan'}), 404
            
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        # Versi ORM dari: "UPDATE tasks SET ..."
        task_to_update.description = data['description']
        db.session.commit()
        
        return jsonify({'message': f'Tugas dengan ID {task_id} berhasil diupdate'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Terjadi error saat PUT: {e}")
        return jsonify({'error': 'Gagal memproses request.'}), 500

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task_endpoint(task_id):
    """Endpoint untuk MENGHAPUS sebuah tugas berdasarkan ID."""
    try:
        # Versi ORM: "SELECT * FROM tasks WHERE id = ?"
        task_to_delete = db.session.get(Task, task_id)
        
        if task_to_delete is None:
            return jsonify({'error': 'Tugas tidak ditemukan'}), 404
            
        # Versi ORM dari: "DELETE FROM tasks WHERE id = ?"
        db.session.delete(task_to_delete)
        db.session.commit()
        
        return jsonify({'message': f'Tugas dengan ID {task_id} berhasil dihapus'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Terjadi error saat DELETE: {e}")
        return jsonify({'error': 'Gagal memproses request.'}), 500

# =======================================================
# BAGIAN 4: INISIALISASI DATABASE & MENJALANKAN SERVER
# =======================================================

# Blok ini hanya berjalan jika file dieksekusi langsung (bukan di-import)
if __name__ == '__main__':
    # Perintah khusus untuk membuat tabel database
    # berdasarkan 'class Task' di atas
    with app.app_context():
        db.create_all()
        
    # Menjalankan server
    app.run(debug=True)