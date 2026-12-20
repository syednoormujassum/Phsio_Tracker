CREATE TABLE session_feedback (
  id TEXT PRIMARY KEY,
  patient_id TEXT NOT NULL REFERENCES users(id),
  session_id TEXT NOT NULL REFERENCES physio_sessions(id),
  source_language TEXT NOT NULL CHECK (source_language IN ('ur', 'hi', 'en')),
  english_text TEXT NOT NULL CHECK (length(trim(english_text)) > 0),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX session_feedback_context ON session_feedback(session_id, created_at);
