CREATE TABLE attendance_changes (
  id VARCHAR(36) PRIMARY KEY,
  attendance_id VARCHAR(36) NOT NULL,
  changed_by VARCHAR(36) NOT NULL,
  previous_status VARCHAR(16) NOT NULL,
  new_status VARCHAR(16) NOT NULL,
  reason VARCHAR(500) NOT NULL,
  changed_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  KEY attendance_changes_record (attendance_id, changed_at),
  CONSTRAINT attendance_changes_record_fk FOREIGN KEY (attendance_id) REFERENCES attendance_records(id),
  CONSTRAINT attendance_changes_user FOREIGN KEY (changed_by) REFERENCES users(id),
  CONSTRAINT attendance_changes_previous_status CHECK (previous_status IN ('present', 'absent')),
  CONSTRAINT attendance_changes_new_status CHECK (new_status IN ('present', 'absent')),
  CONSTRAINT attendance_changes_reason CHECK (CHAR_LENGTH(TRIM(reason)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
