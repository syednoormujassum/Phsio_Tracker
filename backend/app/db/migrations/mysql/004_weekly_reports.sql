CREATE TABLE weekly_report_runs (
  id VARCHAR(36) PRIMARY KEY,
  week_start_local VARCHAR(10) NOT NULL UNIQUE,
  week_end_local VARCHAR(10) NOT NULL,
  status VARCHAR(16) NOT NULL,
  generated_at VARCHAR(32),
  last_error_code VARCHAR(100),
  email_status VARCHAR(16) NOT NULL DEFAULT 'pending',
  email_sent_at VARCHAR(32),
  CONSTRAINT weekly_report_status CHECK (status IN ('ready', 'failed')),
  CONSTRAINT weekly_report_email_status CHECK (email_status IN ('pending', 'sent', 'failed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
