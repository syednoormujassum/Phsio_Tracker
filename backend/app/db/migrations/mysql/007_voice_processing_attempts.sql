CREATE TABLE voice_processing_attempts (
  patient_id VARCHAR(36) NOT NULL,
  dispatched_at VARCHAR(32) NOT NULL,
  KEY voice_processing_attempts_patient_time (patient_id, dispatched_at),
  CONSTRAINT voice_processing_attempts_patient FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
