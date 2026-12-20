# Data Model: Physio Session Attendance Tracker

The deployed MVP uses MySQL; local development and automated tests may use SQLite. Select the engine explicitly with `DATABASE_ENGINE` and provide engine-compatible versioned migrations for the same logical schema. Enable foreign-key enforcement in both engines. Store instants in UTC; use the clinic's configured IANA time-zone identifier when validating local schedules and rendering dates. Use transactions for check-in, attendance correction, report generation, and related audit writes.

## Entities

### Clinic

One clinic configuration for the MVP.

| Field | Description |
|---|---|
| `id` | Primary key |
| `name` | Clinic display name |
| `time_zone` | IANA time-zone name used for session and report boundaries |
| `doctor_email` | Address for report-ready notifications |
| `created_at`, `updated_at` | UTC timestamps |

### User

Authenticated doctor or patient account.

| Field | Description |
|---|---|
| `id` | Primary key |
| `role` | `doctor` or `patient` |
| `email_normalized` | Unique sign-in identifier |
| `display_name` | Name shown in clinic views |
| `password_hash` | Password hash; never return it in API responses |
| `active` | Whether sign-in is allowed |
| `created_at`, `updated_at` | UTC timestamps |

### Login Session

Server-managed authenticated browser session. Persist only a hash of the opaque session token.

| Field | Description |
|---|---|
| `id` | Primary key |
| `user_id` | Foreign key to `User` |
| `token_hash` | Unique hash of the browser session token |
| `expires_at` | UTC expiry |
| `created_at` | UTC creation time |

### Physio Session

One scheduled session occurrence. Recurring-series definitions are out of MVP scope.

| Field | Description |
|---|---|
| `id` | Primary key |
| `title` | Clinic-facing session label |
| `starts_at`, `ends_at` | UTC instants |
| `time_zone` | IANA zone used when the occurrence was scheduled |
| `check_in_opens_at`, `check_in_closes_at` | UTC bounds for the patient check-in window |
| `status` | `scheduled` or `cancelled` |
| `created_by` | Doctor user foreign key |
| `created_at`, `updated_at` | UTC timestamps |

### Enrollment

Patient eligibility and roster history for a session.

| Field | Description |
|---|---|
| `id` | Primary key |
| `session_id` | Foreign key to `Physio Session` |
| `patient_id` | Foreign key to `User` with patient role |
| `enrolled_at` | UTC time enrollment began |
| `removed_at` | Nullable UTC time enrollment ended; retain history |

**Constraints**: A patient may have only one enrollment per session. A patient is eligible for attendance reporting if `enrolled_at <= session.ends_at` and `removed_at` is null or later than `session.ends_at`; later roster changes must not erase completed-session history.

### Attendance Record

Current attendance status for one enrollment.

| Field | Description |
|---|---|
| `id` | Primary key |
| `enrollment_id` | Unique foreign key to `Enrollment` |
| `status` | `present` or `absent` |
| `check_in_at` | Nullable UTC time; set for patient check-in |
| `recorded_by` | Nullable user foreign key; null for system-generated absence |
| `created_at`, `updated_at` | UTC timestamps |

Create `present` atomically at check-in. Accept the exact opening and closing instants of the configured check-in window. After a non-cancelled session ends, create an `absent` row for each eligible enrollment without attendance. A unique enrollment constraint makes retries safe. A cancelled session has no system-generated absence records and is excluded entirely from weekly report totals; existing attendance records remain in patient history.

### Attendance Change

Append-only audit entry for doctor corrections.

| Field | Description |
|---|---|
| `id` | Primary key |
| `attendance_id` | Foreign key to `Attendance Record` |
| `changed_by` | Doctor user foreign key |
| `previous_status`, `new_status` | Status values before and after the correction |
| `reason` | Required correction rationale |
| `changed_at` | UTC timestamp |

Write the updated attendance and its audit entry in one transaction. Do not overwrite or delete prior change entries.

### Weekly Report Run

Tracks preparation and notification for one clinic week. The report's patient-level content is derived from session, enrollment, and attendance data, avoiding a second copy of attendance details.

| Field | Description |
|---|---|
| `id` | Primary key |
| `week_start_local` | Monday date in clinic time; unique |
| `week_end_local` | Sunday date in clinic time |
| `status` | `ready` or `failed` |
| `generated_at` | Nullable UTC time |
| `last_error_code` | Nullable sanitized operational error code |
| `email_status` | `pending`, `sent`, or `failed` |
| `email_sent_at` | Nullable UTC time |

Use the unique week start and transactional updates to make report generation and email retries idempotent. Do not put patient names or attendance in notification messages or operational error details.

### Session Feedback

Patient-confirmed English feedback associated with an attended session.

| Field | Description |
|---|---|
| `id` | Primary key |
| `patient_id` | Foreign key to patient `User` |
| `session_id` | Foreign key to `Physio Session` |
| `source_language` | `ur`, `hi`, or `en` |
| `english_text` | Patient-confirmed text visible to the doctor |
| `created_at`, `updated_at` | UTC timestamps |

Do not persist raw audio or the temporary source-language transcript. Enforce that the patient has a present attendance record for the linked session before accepting feedback. Restrict retrieval to the patient who submitted it and the doctor.

### Voice Processing Attempt

Short-lived accounting metadata for gateway-bound voice requests.

| Field | Description |
|---|---|
| `patient_id` | Patient whose request was dispatched |
| `dispatched_at` | UTC timestamp of the gateway dispatch |

Store no session identifier, audio, transcript, translation, or gateway credentials. Delete records older than 24 hours. Use the patient and timestamp together for rolling request limits across sessions, devices, and API restarts.

## Relationships and Invariants

- One clinic has users, sessions, and report runs.
- A patient may enroll in many sessions; each session may have many patients.
- Each enrollment has at most one current attendance record.
- A present attendance record is created only for an enrolled patient during the configured check-in window.
- An absent record is created only after the session ends, for an eligible enrollment in a non-cancelled session.
- Every doctor correction produces an append-only `Attendance Change` record.
- Every session feedback record belongs to the patient who attended that session.
- Voice processing attempts are patient-scoped and expire after 24 hours.
- Report windows use clinic-local Monday-through-Sunday dates; timestamps remain UTC in storage.
- Authentication, authorization, error responses, and logs must never expose password hashes, session tokens, raw audio, or another patient's private records.
