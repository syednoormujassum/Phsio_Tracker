CREATE TABLE attendance_changes (
  id TEXT PRIMARY KEY,
  attendance_id TEXT NOT NULL REFERENCES attendance_records(id),
  changed_by TEXT NOT NULL REFERENCES users(id),
  previous_status TEXT NOT NULL CHECK (previous_status IN ('present', 'absent')),
  new_status TEXT NOT NULL CHECK (new_status IN ('present', 'absent')),
  reason TEXT NOT NULL CHECK (length(trim(reason)) > 0),
  changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX attendance_changes_record ON attendance_changes(attendance_id, changed_at);
