-- Healthcare Appointment Booking System Database Schema

-- Users table (Patients and Doctors)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('patient', 'doctor')),
    specialty TEXT
);

-- Doctor Availabilities
CREATE TABLE IF NOT EXISTS availabilities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    booked INTEGER DEFAULT 0 CHECK(booked IN (0, 1)),
    FOREIGN KEY (doctor_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Appointments
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    availability_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    status TEXT DEFAULT 'confirmed' CHECK(status IN ('confirmed', 'cancelled', 'completed')),
    rescheduled INTEGER DEFAULT 0 CHECK(rescheduled IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (availability_id) REFERENCES availabilities(id) ON DELETE CASCADE
);

-- Indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_availabilities_doctor ON availabilities(doctor_id);
CREATE INDEX IF NOT EXISTS idx_availabilities_date ON availabilities(date);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_availability ON appointments(availability_id);

-- Demo Data
INSERT INTO users (email, password, name, role, specialty) VALUES
('patient@demo.com', 'hashed_password', 'John Patient', 'patient', NULL),
('doctor@demo.com', 'hashed_password', 'Dr. Sarah Smith', 'doctor', 'Cardiology'),
('doctor2@demo.com', 'hashed_password', 'Dr. Mike Johnson', 'doctor', 'Dermatology');