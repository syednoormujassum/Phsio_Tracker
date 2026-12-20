CREATE TABLE voice_processing_attempts (
  patient_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  dispatched_at TEXT NOT NULL
);

CREATE INDEX voice_processing_attempts_patient_time
  ON voice_processing_attempts(patient_id, dispatched_at);
