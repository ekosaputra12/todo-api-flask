# app.py
import sqlite3
from flask import Flask, jsonify, request

# =======================================================
# BAGIAN 1: OTAK APLIKASI (Class yang Terhubung ke Database)
# =======================================================

class Task:
    """Mewakili satu objek tugas."""
    def __init__(self, task_id, description):
        self.id = task_id
        self.description = description

class TodoList:
    """Mengelola semua logika untuk berinteraksi dengan database tasks."""
    def __init__(self, db_name='database.db'):
        self.db_name = db_name
        self._create_table()

    def _get_db_connection(self):
        """Membuat dan mengembalikan koneksi ke database."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        return conn

    def _create_table(self):
        """Membuat tabel 'tasks' di database jika belum ada."""
        conn = self._get_db_connection()
        conn.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL
            )
        ''')
        conn.commit()
        conn.close()

    def get_all_tasks(self):
        """Mengambil semua tugas dari database."""
        conn = self._get_db_connection()
        tasks_cursor = conn.execute('SELECT id, description FROM tasks').fetchall()
        conn.close()
        return [Task(row['id'], row['description']) for row in tasks_cursor]

    def add_task(self, description):
        """Menambahkan tugas baru ke dalam database."""
        conn = self._get_db_connection()
        conn.execute('INSERT INTO tasks (description) VALUES (?)', (description,))
        conn.commit()
        conn.close()
        
    def delete_task(self, task_id):
        """Menghapus tugas berdasarkan ID-nya dari database."""
        conn = self._get_db_connection()
        task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        
        if task is None:
            conn.close()
            return False

        conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        conn.close()
        return True

    # <-- BARU: Metode untuk meng-update tugas
    def update_task(self, task_id, new_description):
        """Mengubah deskripsi tugas berdasarkan ID-nya."""
        conn = self._get_db_connection()
        task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
        
        if task is None:
            conn.close()
            return False

        # Perintah SQL untuk UPDATE data
        conn.execute('UPDATE tasks SET description = ? WHERE id = ?', (new_description, task_id))
        conn.commit()
        conn.close()
        return True

# =======================================================
# BAGIAN 2: MEMBANGUN SERVER WEB DENGAN FLASK
# =======================================================

app = Flask(__name__)
todo_list = TodoList()

# =======================================================
# BAGIAN 3: ENDPOINT API (URL yang bisa diakses)
# =======================================================

# Endpoint untuk MELIHAT semua tugas
@app.route('/tasks', methods=['GET'])
def get_tasks():
    all_tasks = todo_list.get_all_tasks()
    tasks_as_dict = [{"id": task.id, "description": task.description} for task in all_tasks]
    return jsonify(tasks_as_dict)

# Endpoint untuk MENAMBAH tugas baru
@app.route('/tasks', methods=['POST'])
def add_new_task():
    try:
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        description = data['description']
        todo_list.add_task(description)
        
        return jsonify({'message': f'Tugas "{description}" berhasil ditambahkan'}), 201
    except Exception as e:
        print(f"Terjadi error saat POST: {e}")
        return jsonify({'error': 'Gagal memproses request.'}), 500

# Endpoint untuk MENGHAPUS sebuah tugas berdasarkan ID
@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task_endpoint(task_id):
    success = todo_list.delete_task(task_id)
    if not success:
        return jsonify({'error': 'Tugas tidak ditemukan'}), 404
    return jsonify({'message': f'Tugas dengan ID {task_id} berhasil dihapus'})

# <-- BARU: Endpoint untuk MENGUBAH sebuah tugas berdasarkan ID (Method: PUT)
@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task_endpoint(task_id):
    try:
        data = request.get_json()
        if not data or 'description' not in data or not data['description']:
            return jsonify({'error': 'Data tidak valid, "description" tidak boleh kosong.'}), 400
        
        new_description = data['description']
        success = todo_list.update_task(task_id, new_description)
        
        if not success:
            return jsonify({'error': 'Tugas tidak ditemukan'}), 404
        
        return jsonify({'message': f'Tugas dengan ID {task_id} berhasil diupdate'})
    except Exception as e:
        print(f"Terjadi error saat PUT: {e}")
        return jsonify({'error': 'Gagal memproses request.'}), 500

# =======================================================
# BAGIAN 4: MENJALANKAN SERVER
# =======================================================
if __name__ == '__main__':
    app.run(debug=True)