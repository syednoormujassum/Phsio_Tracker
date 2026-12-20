CREATE TABLE physio_sessions (
  id VARCHAR(36) PRIMARY KEY,
  title VARCHAR(160) NOT NULL,
  starts_at VARCHAR(32) NOT NULL,
  ends_at VARCHAR(32) NOT NULL,
  time_zone VARCHAR(64) NOT NULL,
  check_in_opens_at VARCHAR(32) NOT NULL,
  check_in_closes_at VARCHAR(32) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'scheduled',
  created_by VARCHAR(36) NOT NULL,
  created_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  updated_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  KEY physio_sessions_start (starts_at),
  CONSTRAINT physio_sessions_creator FOREIGN KEY (created_by) REFERENCES users(id),
  CONSTRAINT physio_sessions_status CHECK (status IN ('scheduled', 'cancelled')),
  CONSTRAINT physio_sessions_time CHECK (starts_at < ends_at),
  CONSTRAINT physio_sessions_check_in_time CHECK (check_in_opens_at <= check_in_closes_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE enrollments (
  id VARCHAR(36) PRIMARY KEY,
  session_id VARCHAR(36) NOT NULL,
  patient_id VARCHAR(36) NOT NULL,
  enrolled_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  removed_at VARCHAR(32),
  UNIQUE KEY enrollments_session_patient (session_id, patient_id),
  KEY enrollments_patient (patient_id),
  CONSTRAINT enrollments_session FOREIGN KEY (session_id) REFERENCES physio_sessions(id),
  CONSTRAINT enrollments_patient FOREIGN KEY (patient_id) REFERENCES users(id),
  CONSTRAINT enrollments_time CHECK (removed_at IS NULL OR removed_at >= enrolled_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
