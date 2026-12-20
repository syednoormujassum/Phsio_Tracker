CREATE TABLE attendance_records (
  id VARCHAR(36) PRIMARY KEY,
  enrollment_id VARCHAR(36) NOT NULL UNIQUE,
  status VARCHAR(16) NOT NULL,
  check_in_at VARCHAR(32),
  recorded_by VARCHAR(36),
  created_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  updated_at VARCHAR(32) NOT NULL DEFAULT (DATE_FORMAT(UTC_TIMESTAMP(3), '%Y-%m-%dT%H:%i:%s.%fZ')),
  KEY attendance_created_at (check_in_at),
  CONSTRAINT attendance_enrollment FOREIGN KEY (enrollment_id) REFERENCES enrollments(id),
  CONSTRAINT attendance_recorder FOREIGN KEY (recorded_by) REFERENCES users(id),
  CONSTRAINT attendance_status CHECK (status IN ('present', 'absent'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
