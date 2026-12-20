CREATE TABLE weekly_report_runs (
  id TEXT PRIMARY KEY,
  week_start_local TEXT NOT NULL UNIQUE,
  week_end_local TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('ready', 'failed')),
  generated_at TEXT,
  last_error_code TEXT,
  email_status TEXT NOT NULL DEFAULT 'pending' CHECK (email_status IN ('pending', 'sent', 'failed')),
  email_sent_at TEXT
);
