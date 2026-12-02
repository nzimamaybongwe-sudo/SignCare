-- ============================================================
-- SIGNCARE - Healthcare Communication Platform
-- Database Schema
-- ============================================================

CREATE DATABASE IF NOT EXISTS signcare_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE signcare_db;

-- ============================================================
-- TABLE 1: FACILITIES
-- ============================================================
CREATE TABLE IF NOT EXISTS facilities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    type ENUM('public_hospital','private_hospital','clinic','other') DEFAULT 'public_hospital',
    address TEXT,
    city VARCHAR(100),
    country VARCHAR(100) DEFAULT 'Eswatini',
    contact_email VARCHAR(191),
    contact_phone VARCHAR(30),
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 2: DEPARTMENTS
-- ============================================================
CREATE TABLE IF NOT EXISTS departments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    facility_id INT NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 3: USERS (Practitioners + Admins)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    facility_id INT,
    department_id INT,
    email VARCHAR(191) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    role ENUM('system_admin','facility_admin','practitioner','kiosk') NOT NULL DEFAULT 'practitioner',
    profession VARCHAR(100),
    is_active TINYINT(1) DEFAULT 1,
    last_login DATETIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE SET NULL,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 4: KIOSKS
-- ============================================================
CREATE TABLE IF NOT EXISTS kiosks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    facility_id INT NOT NULL,
    department_id INT,
    kiosk_code VARCHAR(50) NOT NULL UNIQUE,
    label VARCHAR(200),
    location_description TEXT,
    is_active TINYINT(1) DEFAULT 1,
    last_heartbeat DATETIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (facility_id) REFERENCES facilities(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 5: SESSIONS (Patient Communication Sessions)
-- ============================================================
CREATE TABLE IF NOT EXISTS sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    kiosk_id INT NOT NULL,
    session_token VARCHAR(100) NOT NULL UNIQUE,
    patient_identifier VARCHAR(100),
    patient_name_given VARCHAR(100),
    status ENUM('active','waiting','in_consultation','completed','abandoned') DEFAULT 'active',
    communication_mode ENUM('sign_language','text','mixed') DEFAULT 'sign_language',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME,
    assigned_practitioner_id INT,
    department_id INT,
    priority ENUM('routine','urgent','emergency') DEFAULT 'routine',
    FOREIGN KEY (kiosk_id) REFERENCES kiosks(id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_practitioner_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 6: SYMPTOM COLLECTION (Structured Q&A)
-- ============================================================
CREATE TABLE IF NOT EXISTS symptom_collection (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    question_key VARCHAR(100) NOT NULL,
    question_text TEXT NOT NULL,
    answer_text TEXT,
    answer_source ENUM('sign_recognition','text_input','chatbot_selection') DEFAULT 'text_input',
    confidence_score DECIMAL(5,4),
    requires_clarification TINYINT(1) DEFAULT 0,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 7: MESSAGES (Two-Way Communication)
-- ============================================================
CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    direction ENUM('patient_to_practitioner','practitioner_to_patient','system') NOT NULL,
    content_type ENUM('text','sign_translation','sign_video','audio','structured_summary') DEFAULT 'text',
    content TEXT NOT NULL,
    raw_sign_data JSON,
    confidence_score DECIMAL(5,4),
    is_flagged TINYINT(1) DEFAULT 0,
    flag_reason VARCHAR(255),
    sender_user_id INT,
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (sender_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 8: CONSULTATION SUMMARIES
-- ============================================================
CREATE TABLE IF NOT EXISTS consultation_summaries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL UNIQUE,
    practitioner_id INT,
    chief_complaint TEXT,
    reported_symptoms TEXT,
    pain_location VARCHAR(200),
    symptom_duration VARCHAR(100),
    current_medications TEXT,
    known_allergies TEXT,
    additional_notes TEXT,
    summary_status ENUM('draft','reviewed','finalised') DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at DATETIME,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (practitioner_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 9: SIGN VOCABULARY (Reference Dataset)
-- ============================================================
CREATE TABLE IF NOT EXISTS sign_vocabulary (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sign_label VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    category ENUM('greeting','symptom','body_part','medication','question','response','emergency','other') DEFAULT 'other',
    example_sentence TEXT,
    is_validated TINYINT(1) DEFAULT 0,
    validated_by INT,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (validated_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 10: SIGN RESPONSES (Pre-approved practitioner responses)
-- ============================================================
CREATE TABLE IF NOT EXISTS sign_responses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    label VARCHAR(200) NOT NULL,
    text_content TEXT NOT NULL,
    video_url VARCHAR(500),
    category VARCHAR(100),
    is_approved TINYINT(1) DEFAULT 0,
    approved_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABLE 11: AUDIT LOG
-- ============================================================
CREATE TABLE IF NOT EXISTS audit_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    session_id INT,
    action VARCHAR(100) NOT NULL,
    description TEXT,
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- SEED: Default facility and demo accounts
-- ============================================================
INSERT IGNORE INTO facilities (id, name, type, address, city, country)
VALUES (1, 'Demo Healthcare Facility', 'public_hospital', 'Hospital Road, Mbabane', 'Mbabane', 'Eswatini');

INSERT IGNORE INTO departments (id, facility_id, name, description)
VALUES
(1, 1, 'Outpatient Department (OPD)', 'General outpatient consultations'),
(2, 1, 'Emergency & Casualty', 'Emergency and urgent care'),
(3, 1, 'Maternal & Child Health', 'Antenatal, postnatal and child health services');

INSERT IGNORE INTO kiosks (id, facility_id, department_id, kiosk_code, label, location_description)
VALUES (1, 1, 1, 'KIOSK-OPD-001', 'OPD Reception Kiosk 1', 'Main OPD entrance, next to reception desk');

SELECT 'SignCare schema initialized successfully.' AS Result;
