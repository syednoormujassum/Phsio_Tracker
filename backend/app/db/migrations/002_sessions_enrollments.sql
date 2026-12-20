CREATE TABLE physio_sessions (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  starts_at TEXT NOT NULL,
  ends_at TEXT NOT NULL,
  time_zone TEXT NOT NULL,
  check_in_opens_at TEXT NOT NULL,
  check_in_closes_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'cancelled')),
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  CHECK (starts_at < ends_at),
  CHECK (check_in_opens_at <= check_in_closes_at)
);

CREATE INDEX physio_sessions_start ON physio_sessions(starts_at);

CREATE TABLE enrollments (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES physio_sessions(id),
  patient_id TEXT NOT NULL REFERENCES users(id),
  enrolled_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  removed_at TEXT,
  UNIQUE (session_id, patient_id),
  CHECK (removed_at IS NULL OR removed_at >= enrolled_at)
);

CREATE INDEX enrollments_patient ON enrollments(patient_id);
