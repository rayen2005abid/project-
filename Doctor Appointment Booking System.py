from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

DATABASE = 'healthcare.db'

# Database initialization
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            specialty TEXT
        )
    ''')
    
    # Availabilities table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS availabilities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            booked INTEGER DEFAULT 0,
            FOREIGN KEY (doctor_id) REFERENCES users(id)
        )
    ''')
    
    # Appointments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            availability_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT DEFAULT 'confirmed',
            rescheduled INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES users(id),
            FOREIGN KEY (availability_id) REFERENCES availabilities(id)
        )
    ''')
    
    # Insert demo users
    try:
        cursor.execute('''
            INSERT INTO users (email, password, name, role, specialty)
            VALUES (?, ?, ?, ?, ?)
        ''', ('patient@demo.com', generate_password_hash('patient123'), 'John Patient', 'patient', None))
        
        cursor.execute('''
            INSERT INTO users (email, password, name, role, specialty)
            VALUES (?, ?, ?, ?, ?)
        ''', ('doctor@demo.com', generate_password_hash('doctor123'), 'Dr. Sarah Smith', 'doctor', 'Cardiology'))
        
        cursor.execute('''
            INSERT INTO users (email, password, name, role, specialty)
            VALUES (?, ?, ?, ?, ?)
        ''', ('doctor2@demo.com', generate_password_hash('doctor123'), 'Dr. Mike Johnson', 'doctor', 'Dermatology'))
    except sqlite3.IntegrityError:
        pass  # Users already exist
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# AUTH ENDPOINTS
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        hashed_password = generate_password_hash(data['password'])
        cursor.execute('''
            INSERT INTO users (email, password, name, role, specialty)
            VALUES (?, ?, ?, ?, ?)
        ''', (data['email'], hashed_password, data['name'], data['role'], data.get('specialty')))
        conn.commit()
        
        return jsonify({'message': 'Registration successful'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Email already exists'}), 400
    finally:
        conn.close()

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM users WHERE email = ?', (data['email'],))
    user = cursor.fetchone()
    conn.close()
    
    if user and check_password_hash(user['password'], data['password']):
        return jsonify({
            'id': user['id'],
            'email': user['email'],
            'name': user['name'],
            'role': user['role'],
            'specialty': user['specialty']
        }), 200
    
    return jsonify({'error': 'Invalid credentials'}), 401

# AVAILABILITY ENDPOINTS
@app.route('/api/availabilities', methods=['GET'])
def get_availabilities():
    doctor_id = request.args.get('doctor_id')
    date = request.args.get('date')
    specialty = request.args.get('specialty')
    
    conn = get_db()
    cursor = conn.cursor()
    
    query = '''
        SELECT a.*, u.name as doctor_name, u.specialty
        FROM availabilities a
        JOIN users u ON a.doctor_id = u.id
        WHERE 1=1
    '''
    params = []
    
    if doctor_id:
        query += ' AND a.doctor_id = ?'
        params.append(doctor_id)
    if date:
        query += ' AND a.date = ?'
        params.append(date)
    if specialty:
        query += ' AND u.specialty = ?'
        params.append(specialty)
    
    cursor.execute(query, params)
    availabilities = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(availabilities), 200

@app.route('/api/availabilities', methods=['POST'])
def create_availability():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    # Check for overlapping availability
    cursor.execute('''
        SELECT * FROM availabilities
        WHERE doctor_id = ? AND date = ?
        AND ((start_time <= ? AND end_time > ?) OR (start_time < ? AND end_time >= ?))
    ''', (data['doctor_id'], data['date'], data['start_time'], data['start_time'], 
          data['end_time'], data['end_time']))
    
    if cursor.fetchone():
        conn.close()
        return jsonify({'error': 'Overlapping availability detected'}), 400
    
    cursor.execute('''
        INSERT INTO availabilities (doctor_id, date, start_time, end_time)
        VALUES (?, ?, ?, ?)
    ''', (data['doctor_id'], data['date'], data['start_time'], data['end_time']))
    
    conn.commit()
    availability_id = cursor.lastrowid
    
    cursor.execute('''
        SELECT a.*, u.name as doctor_name, u.specialty
        FROM availabilities a
        JOIN users u ON a.doctor_id = u.id
        WHERE a.id = ?
    ''', (availability_id,))
    
    availability = dict(cursor.fetchone())
    conn.close()
    
    return jsonify(availability), 201

@app.route('/api/availabilities/<int:id>', methods=['DELETE'])
def delete_availability(id):
    conn = get_db()
    cursor = conn.cursor()
    
    # Get availability details
    cursor.execute('SELECT * FROM availabilities WHERE id = ?', (id,))
    availability = cursor.fetchone()
    
    if not availability:
        conn.close()
        return jsonify({'error': 'Availability not found'}), 404
    
    # Find affected appointments
    cursor.execute('''
        SELECT a.*, u.name as patient_name
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        WHERE a.availability_id = ?
    ''', (id,))
    affected_appointments = cursor.fetchall()
    
    # Try to reschedule
    rescheduled = []
    for apt in affected_appointments:
        cursor.execute('''
            SELECT a.*, u.name as doctor_name, u.specialty
            FROM availabilities a
            JOIN users u ON a.doctor_id = u.id
            WHERE a.booked = 0 AND u.specialty = (
                SELECT specialty FROM users WHERE id = ?
            ) AND a.date >= date('now') AND a.doctor_id != ?
            LIMIT 1
        ''', (availability['doctor_id'], availability['doctor_id']))
        
        alternative = cursor.fetchone()
        
        if alternative:
            cursor.execute('''
                UPDATE appointments
                SET availability_id = ?, date = ?, time = ?, rescheduled = 1
                WHERE id = ?
            ''', (alternative['id'], alternative['date'], alternative['start_time'], apt['id']))
            
            cursor.execute('UPDATE availabilities SET booked = 1 WHERE id = ?', (alternative['id'],))
            rescheduled.append(apt['id'])
    
    # Delete availability
    cursor.execute('DELETE FROM availabilities WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Availability deleted',
        'rescheduled_count': len(rescheduled)
    }), 200

# APPOINTMENT ENDPOINTS
@app.route('/api/appointments', methods=['GET'])
def get_appointments():
    patient_id = request.args.get('patient_id')
    doctor_id = request.args.get('doctor_id')
    
    conn = get_db()
    cursor = conn.cursor()
    
    query = '''
        SELECT 
            a.*,
            p.name as patient_name,
            d.name as doctor_name,
            d.specialty,
            av.date,
            av.start_time as time
        FROM appointments a
        JOIN users p ON a.patient_id = p.id
        JOIN availabilities av ON a.availability_id = av.id
        JOIN users d ON av.doctor_id = d.id
        WHERE 1=1
    '''
    params = []
    
    if patient_id:
        query += ' AND a.patient_id = ?'
        params.append(patient_id)
    if doctor_id:
        query += ' AND av.doctor_id = ?'
        params.append(doctor_id)
    
    cursor.execute(query, params)
    appointments = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(appointments), 200

@app.route('/api/appointments', methods=['POST'])
def create_appointment():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if slot is available
    cursor.execute('SELECT booked FROM availabilities WHERE id = ?', (data['availability_id'],))
    slot = cursor.fetchone()
    
    if not slot:
        conn.close()
        return jsonify({'error': 'Slot not found'}), 404
    
    if slot['booked']:
        conn.close()
        return jsonify({'error': 'Slot already booked'}), 400
    
    # Create appointment
    cursor.execute('''
        INSERT INTO appointments (patient_id, availability_id, date, time)
        VALUES (?, ?, ?, ?)
    ''', (data['patient_id'], data['availability_id'], data['date'], data['time']))
    
    # Mark slot as booked
    cursor.execute('UPDATE availabilities SET booked = 1 WHERE id = ?', (data['availability_id'],))
    
    conn.commit()
    appointment_id = cursor.lastrowid
    
    cursor.execute('''
        SELECT 
            a.*,
            p.name as patient_name,
            d.name as doctor_name,
            d.specialty
        FROM appointments a
        JOIN users p ON a.patient_id = p.id
        JOIN availabilities av ON a.availability_id = av.id
        JOIN users d ON av.doctor_id = d.id
        WHERE a.id = ?
    ''', (appointment_id,))
    
    appointment = dict(cursor.fetchone())
    conn.close()
    
    return jsonify(appointment), 201

@app.route('/api/appointments/<int:id>', methods=['DELETE'])
def cancel_appointment(id):
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('SELECT availability_id FROM appointments WHERE id = ?', (id,))
    appointment = cursor.fetchone()
    
    if not appointment:
        conn.close()
        return jsonify({'error': 'Appointment not found'}), 404
    
    # Delete appointment
    cursor.execute('DELETE FROM appointments WHERE id = ?', (id,))
    
    # Free up the slot
    cursor.execute('UPDATE availabilities SET booked = 0 WHERE id = ?', 
                   (appointment['availability_id'],))
    
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Appointment cancelled'}), 200

if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        init_db()
    app.run(debug=True, port=5000)