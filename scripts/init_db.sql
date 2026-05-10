-- Healthcare Workflow Database Schema
-- Used when agent_config.json database.mode = "real"

CREATE DATABASE IF NOT EXISTS healthcare_workflow;
USE healthcare_workflow;

CREATE TABLE IF NOT EXISTS patients (
    patient_id   VARCHAR(50)  PRIMARY KEY,
    name         VARCHAR(255) NOT NULL,
    dob          DATE         NOT NULL,
    insurance_id VARCHAR(50)  NOT NULL,
    status       VARCHAR(20)  NOT NULL DEFAULT 'active',
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS eligibility (
    id               INT          AUTO_INCREMENT PRIMARY KEY,
    patient_id       VARCHAR(50)  NOT NULL,
    plan_type        VARCHAR(100) NOT NULL,
    coverage_start   DATE         NOT NULL,
    coverage_end     DATE         NOT NULL,
    copay            DECIMAL(8,2) NOT NULL DEFAULT 0.00,
    eligible         TINYINT(1)   NOT NULL DEFAULT 1,
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
);

CREATE TABLE IF NOT EXISTS workflow_queue (
    queue_id     VARCHAR(50)  PRIMARY KEY,
    patient_id   VARCHAR(50)  NOT NULL,
    request_type VARCHAR(100) NOT NULL,
    priority     VARCHAR(20)  NULL,
    status       VARCHAR(20)  NOT NULL DEFAULT 'pending',
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
);

-- Sample data matching simulation mock_data.py

INSERT INTO patients (patient_id, name, dob, insurance_id, status) VALUES
('P001', 'James Carter',  '1978-04-12', 'INS-9921', 'active'),
('P002', 'Maria Santos',  '1965-09-30', 'INS-4437', 'active'),
('P003', 'David Nguyen',  '1990-01-15', 'INS-7723', 'active'),
('P004', 'Angela Brooks', '1955-07-22', 'INS-3381', 'active');

INSERT INTO eligibility (patient_id, plan_type, coverage_start, coverage_end, copay, eligible) VALUES
('P001', 'PPO',                '2025-01-01', '2025-12-31', 25.00, 1),
('P002', 'HMO',                '2025-01-01', '2025-12-31', 15.00, 1),
('P003', 'PPO',                '2024-01-01', '2024-12-31', 30.00, 0),
('P004', 'Medicare Advantage', '2025-01-01', '2025-12-31',  0.00, 1);

INSERT INTO workflow_queue (queue_id, patient_id, request_type, priority, status, created_at) VALUES
('Q-10041', 'P001', 'prior_authorization', NULL, 'pending', '2025-05-09 08:30:00'),
('Q-10042', 'P002', 'referral',            NULL, 'pending', '2025-05-09 09:00:00'),
('Q-10043', 'P003', 'prior_authorization', NULL, 'pending', '2025-05-09 09:15:00'),
('Q-10044', 'P004', 'prior_authorization', NULL, 'pending', '2025-05-09 09:30:00');
