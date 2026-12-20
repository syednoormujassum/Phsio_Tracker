CREATE TABLE session_feedback (
  id VARCHAR(36) PRIMARY KEY,
  patient_id VARCHAR(36) NOT NULL,
  session_id VARCHAR(36) NOT NULL,
  source_language VARCHAR(8) NOT NULL,
  english_text TEXT NOT NULL,
  created_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  updated_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  KEY session_feedback_context (session_id, created_at),
  CONSTRAINT session_feedback_patient FOREIGN KEY (patient_id) REFERENCES users(id),
  CONSTRAINT session_feedback_session FOREIGN KEY (session_id) REFERENCES physio_sessions(id),
  CONSTRAINT session_feedback_language CHECK (source_language IN ('ur', 'hi', 'en')),
  CONSTRAINT session_feedback_text CHECK (CHAR_LENGTH(TRIM(english_text)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
