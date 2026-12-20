# Tasks: Physio Session Attendance Tracker

**Input**: Design documents from `specs/001-physio-attendance-tracker/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml), [quickstart.md](./quickstart.md)

**Tests**: Tests are included because the project constitution requires test-first development. Write focused tests before implementation and verify that they fail for the intended missing behavior.

**Organization**: Tasks are grouped by user story so each feature slice can be implemented and validated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Tasks can run in parallel because they edit different files and have no unfinished prerequisites.
- **[Story]**: User-story label for story-specific tasks.
- Each task names the exact file path(s) to create or update.

## Phase 1: Setup

**Purpose**: Create the JavaScript frontend and Python FastAPI backend scaffolds.

- [x] T001 Create the npm workspace scripts and shared ignore rules in `package.json` and `.gitignore`.
- [x] T002 [P] Create the React/Vite vanilla JavaScript client, entry point, and UI test scripts in `frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`, and `frontend/src/main.jsx`.
- [x] T003 [P] Create the FastAPI application, backend requirements, and pytest configuration in `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/app/main.py`, and `backend/pytest.ini`.
- [x] T004 [P] Add safe local configuration examples, validated clinic settings, one-time doctor bootstrap, and initial setup instructions in `.env.example`, `backend/app/core/config.py`, `backend/app/cli.py`, and `README.md`.

---

## Phase 2: Foundational

**Purpose**: Build database, authentication, and shared UI/security foundations required by all stories.

**⚠️ CRITICAL**: Complete this phase before beginning user-story implementation.

- [x] T005 Write failing SQLite connection, migration, foreign-key, uniqueness, and transaction tests in `backend/tests/integration/test_database.py`.
- [x] T006 Implement per-request SQLite connections, WAL settings, and ordered migrations in `backend/app/db/connection.py` and `backend/app/db/migrations.py`.
- [x] T007 Create the identity migration in `backend/app/db/migrations/001_identity.sql`, using canonical field definitions in `data-model.md` for `Clinic.id`, `Clinic.name`, `Clinic.time_zone`, `Clinic.doctor_email`, `Clinic.created_at`, `Clinic.updated_at`, `User.id`, `User.role`, `User.email_normalized`, `User.display_name`, `User.password_hash`, `User.active`, `User.created_at`, `User.updated_at`, `Login Session.id`, `Login Session.user_id`, `Login Session.token_hash`, `Login Session.expires_at`, and `Login Session.created_at`.
- [x] T008 Write failing authentication, role-isolation, invalid-input, and sensitive-data-redaction tests in `backend/tests/integration/test_auth.py`.
- [x] T009 Implement Argon2 password verification, opaque server-side login sessions, secure cookie handling, logout, and auth routes in `backend/app/auth/session_service.py` and `backend/app/api/auth.py`.
- [x] T010 Implement FastAPI auth dependencies, consistent error responses, request validation, and sensitive-data redaction in `backend/app/api/dependencies.py`, `backend/app/core/errors.py`, and `backend/app/main.py`.
- [x] T011 [P] Create the shared React app shell and accessible neutral/teal design tokens in `frontend/src/App.jsx` and `frontend/src/styles/theme.css`.

**Checkpoint**: Database migrations, sign-in, role checks, error handling, and shared app styling are ready for story work.

---

## Phase 3: User Story 1 - Patient Checks In to a Session (Priority: P1) 🎯 MVP

**Goal**: Let a signed-in patient check in once to an eligible session and review only their own attendance.

**Independent Test**: With a synthetic enrolled patient and session, check in within the configured window, verify a single present record and patient history, then verify duplicate, closed-window, cancelled-session, and other-patient access attempts are rejected.

### Tests for User Story 1

> Write these tests first and confirm they fail before implementation.

- [x] T012 [P] [US1] Write API integration tests for eligible, duplicate, early/late, cancelled, and unauthorized check-ins in `backend/tests/integration/test_patient_attendance.py`.
- [x] T013 [P] [US1] Write patient attendance page tests for session visibility, check-in feedback, history, and access errors in `frontend/src/pages/PatientAttendance.test.jsx`.

### Implementation for User Story 1

- [x] T014 [US1] Create scheduled-session and enrollment tables in `backend/app/db/migrations/002_sessions_enrollments.sql`, using canonical definitions in `data-model.md` for `Physio Session.id`, `Physio Session.title`, `Physio Session.starts_at`, `Physio Session.ends_at`, `Physio Session.time_zone`, `Physio Session.check_in_opens_at`, `Physio Session.check_in_closes_at`, `Physio Session.status`, `Physio Session.created_by`, `Physio Session.created_at`, `Physio Session.updated_at`, `Enrollment.id`, `Enrollment.session_id`, `Enrollment.patient_id`, `Enrollment.enrolled_at`, and `Enrollment.removed_at`.
- [x] T015 [US1] Create the attendance table in `backend/app/db/migrations/003_attendance.sql`, using canonical definitions in `data-model.md` for `Attendance Record.id`, `Attendance Record.enrollment_id`, `Attendance Record.status`, `Attendance Record.check_in_at`, `Attendance Record.recorded_by`, `Attendance Record.created_at`, and `Attendance Record.updated_at`.
- [x] T016 [US1] Implement atomic check-in, attendance history, eligibility, and duplicate prevention in `backend/app/services/attendance_service.py`.
- [x] T017 [US1] Add patient session, check-in, and personal attendance endpoints in `backend/app/api/attendance.py` and register them in `backend/app/main.py`.
- [x] T018 [US1] Build the responsive patient session/check-in/history views and API calls in `frontend/src/pages/PatientAttendance.jsx`, `frontend/src/services/patient-api.js`, and `frontend/src/styles/patient-attendance.css`.

**Checkpoint**: A patient can complete the P1 check-in journey without doctor report features.

---

## Phase 4: User Story 2 - Doctor Reviews Weekly Attendance (Priority: P1)

**Goal**: Prepare accurate weekly attendance reports, notify the doctor without including patient details in email, and expose attendance trends.

**Independent Test**: For a completed test week with present, absent, and cancelled-session enrollments, verify local Monday-to-Sunday boundaries, correct status counts, report availability, notification-only email, and recoverable failure states.

### Tests for User Story 2

> Write these tests first and confirm they fail before implementation.

- [x] T019 [P] [US2] Write report integration tests for present/absent status, cancellations, empty weeks, time-zone boundaries, retry, and email privacy in `backend/tests/integration/test_weekly_report.py`.
- [x] T020 [P] [US2] Write doctor report view tests for weekly status, patient trends, and report/email failure messages in `frontend/src/pages/DoctorWeeklyReport.test.jsx`.

### Implementation for User Story 2

- [x] T021 [US2] Create weekly report run storage in `backend/app/db/migrations/004_weekly_reports.sql`, using canonical definitions in `data-model.md` for `Weekly Report Run.id`, `Weekly Report Run.week_start_local`, `Weekly Report Run.week_end_local`, `Weekly Report Run.status`, `Weekly Report Run.generated_at`, `Weekly Report Run.last_error_code`, `Weekly Report Run.email_status`, and `Weekly Report Run.email_sent_at`.
- [x] T022 [US2] Implement idempotent session closeout, weekly report queries, patient totals, and explicit empty/failed states in `backend/app/services/report_service.py`.
- [x] T023 [US2] Implement the restart-safe local-time report job and notification-only SMTP retry handling in `backend/app/main.py` and `backend/app/services/email_notifier.py`.
- [x] T024 [US2] Add doctor-only weekly report, clinic configuration, and date-range patient attendance endpoints in `backend/app/api/reports.py`, `backend/app/api/clinic.py`, and `backend/app/api/attendance.py`, registered in `backend/app/main.py`.
- [x] T025 [US2] Build the responsive doctor weekly report and attendance trend views in `frontend/src/pages/DoctorWeeklyReport.jsx`, `frontend/src/services/report-api.js`, and `frontend/src/styles/doctor-reports.css`.

**Checkpoint**: The doctor can review the prior week in the authenticated app and receives a private notification link.

---

## Phase 5: User Story 3 - Doctor Maintains Patients and Sessions (Priority: P2)

**Goal**: Let the doctor provision patient accounts, maintain session rosters, cancel sessions, and make traceable attendance corrections.

**Independent Test**: As a signed-in doctor, create/deactivate a patient, schedule and roster a session, cancel a session, then correct an attendance status with a reason and confirm the audit trail is retained.

### Tests for User Story 3

> Write these tests first and confirm they fail before implementation.

- [x] T026 [P] [US3] Write doctor API integration tests for patient management, session scheduling/rosters, cancellation, and correction audit behavior in `backend/tests/integration/test_clinic_management.py`.
- [x] T027 [P] [US3] Write clinic administration view tests for patient and session management forms and validation messages in `frontend/src/pages/ClinicAdmin.test.jsx`.

### Implementation for User Story 3

- [x] T028 [US3] Add doctor-only patient create, update, and deactivate services and routes in `backend/app/services/patient_service.py` and `backend/app/api/patients.py`.
- [x] T029 [US3] Add doctor-only session create/update/reschedule/cancel and enrollment-roster services and routes in `backend/app/services/session_service.py` and `backend/app/api/sessions.py`.
- [x] T030 [US3] Create append-only attendance correction audit storage in `backend/app/db/migrations/005_attendance_changes.sql`, using canonical definitions in `data-model.md` for `Attendance Change.id`, `Attendance Change.attendance_id`, `Attendance Change.changed_by`, `Attendance Change.previous_status`, `Attendance Change.new_status`, `Attendance Change.reason`, and `Attendance Change.changed_at`.
- [x] T031 [US3] Implement transactional attendance correction and doctor-only correction endpoint in `backend/app/services/attendance_correction_service.py` and `backend/app/api/attendance.py`.
- [x] T032 [US3] Build doctor patient/account, session schedule, roster, and correction views in `frontend/src/pages/ClinicAdmin.jsx`, `frontend/src/services/admin-api.js`, and `frontend/src/styles/clinic-admin.css`.

**Checkpoint**: The doctor can maintain the roster and schedule that patient check-in and weekly reports depend on.

---

## Phase 6: User Story 4 - Patient Submits Voice Feedback (Priority: P2)

**Goal**: Capture optional Urdu, Hindi, or English session feedback, return a reviewable English result, and expose confirmed English feedback only to the patient and doctor.

**Independent Test**: With a synthetic patient marked present for a session, submit representative consented Urdu, Hindi, and English recordings; review or discard the returned text; verify only confirmed English text and source-language metadata persist and the doctor cannot access audio.

### Tests for User Story 4

> Write these tests first and confirm they fail before implementation.

- [x] T033 [P] [US4] Write feedback API tests for consent, language mapping, provider errors, attended-session ownership, text confirmation, and no-audio persistence in `backend/tests/integration/test_session_feedback.py`.
- [x] T034 [P] [US4] Write patient voice feedback UI tests for microphone denial, language choice, review/edit/cancel/submit, and processing failures in `frontend/src/pages/SessionFeedback.test.jsx`.

### Implementation for User Story 4

- [x] T035 [US4] Create session feedback storage in `backend/app/db/migrations/006_session_feedback.sql`, using canonical definitions in `data-model.md` for `Session Feedback.id`, `Session Feedback.patient_id`, `Session Feedback.session_id`, `Session Feedback.source_language`, `Session Feedback.english_text`, `Session Feedback.created_at`, and `Session Feedback.updated_at`.
- [x] T036 [US4] Implement the server-side speech/translation provider boundary and Urdu/Hindi/English language mapping in `backend/app/services/speech_processor.py`; use a fake provider in tests and keep any real provider disabled until clinic approval.
- [x] T037 [US4] Add consent-gated, size/duration-limited in-memory audio transcription endpoint in `backend/app/api/feedback.py`; enforce the two-minute browser capture limit and server upload size limit, and do not persist or log audio or temporary source transcripts.
- [x] T038 [US4] Implement attended-session feedback ownership, confirmed English-text persistence, and doctor/patient retrieval in `backend/app/services/feedback_service.py` and `backend/app/api/feedback.py`.
- [x] T039 [US4] Build patient recording/review/edit/submit flows and doctor English-feedback view in `frontend/src/pages/SessionFeedback.jsx`, `frontend/src/pages/DoctorFeedback.jsx`, and `frontend/src/services/feedback-api.js`.

**Checkpoint**: Patients can submit reviewed English feedback without retaining audio, subject to the clinic's approved processor.

---

## Phase 7: Polish and Cross-Cutting Concerns

**Purpose**: Complete operational readiness and validate the full feature against the design documents.

- [x] T040 Write failing SQLite backup/restore integration tests in `backend/tests/integration/test_database_backup.py`.
- [x] T041 Implement SQLite-consistent backup and restore procedures and document persistent-volume requirements in `backend/app/db/backup.py` and `docs/operations.md`.
- [x] T042 Add cross-story synthetic end-to-end tests for patient check-in, report generation, administration, and voice feedback in `backend/tests/integration/test_attendance_e2e.py`.
- [x] T043 Document the clinic time zone, doctor email, session secret, and approved speech-provider configuration gates in `docs/operations.md` and `.env.example`; do not enable real patient voice processing before privacy and consent approval.
- [x] T044 Run the completed local validation scenarios and update actual setup/test commands and expected outcomes in `specs/001-physio-attendance-tracker/quickstart.md` and `README.md`.
- [x] T045 [US4] Add the configured LiteLLM Responses adapter for the OpenAI `gpt-6.3-astra` model, safe response validation, and server-side gateway settings in `backend/app/services/speech_processor.py`, `backend/app/core/config.py`, `backend/app/main.py`, and `.env.example`.
- [x] T046 [US4] Add persistent patient-scoped rolling request limits, `Retry-After` responses, and 24-hour accounting cleanup in `backend/app/db/migrations/007_voice_processing_attempts.sql`, `backend/app/services/voice_rate_limiter.py`, `backend/app/api/feedback.py`, and `backend/app/main.py`.
- [x] T047 [US4] Cache only non-sensitive LiteLLM model metadata for five minutes and expose it to doctors in `backend/app/services/speech_processor.py` and `backend/app/api/feedback.py`.
- [x] T048 [US4] Add mocked gateway/rate-limit tests and update setup, privacy, and operations documentation in `backend/tests/integration/test_speech_processor.py`, `backend/tests/integration/test_session_feedback.py`, `README.md`, `docs/operations.md`, `specs/001-physio-attendance-tracker/quickstart.md`, `steps.doc`, and `application_working.doc`.

---

## Phase 8: User Story 5 - Deploy with MySQL and Streamlit

**Goal**: Run all clinic workflows through a self-hosted Streamlit UI backed by the existing FastAPI service, with MySQL for deployment and SQLite for local development/tests.

**Independent Test**: Run the Streamlit app against a test FastAPI service and verify isolated login sessions, doctor and patient workflows, logout/expiry handling, audio review, and equivalent backend behavior. Run the optional MySQL migration and workflow tests against an empty disposable MySQL 8.0.16+ schema.

- [x] T049 [US5] Add database selection, SQL translation, sanitized database-error, and per-session API-client tests in `backend/tests/integration/test_database_engines.py` and `backend/tests/integration/test_streamlit_api_client.py`.
- [x] T050 [US5] Add explicit SQLite/MySQL settings, the PyMySQL connection adapter, engine-aware transactions, and SQLite-preserving migration initialization in `backend/app/core/config.py`, `backend/app/db/connection.py`, `backend/app/db/migrations.py`, and `backend/requirements.txt`.
- [x] T051 [US5] Add MySQL 8 migrations and adapt service upserts/timestamps to retain existing workflow semantics in `backend/app/db/migrations/mysql/` and `backend/app/services/`.
- [x] T052 [US5] Build the per-user FastAPI HTTP client, cookie isolation, logout cleanup, and Streamlit UI in `backend/streamlit_app/`; add `backend/streamlit_app/requirements.txt`.
- [x] T053 [US5] Implement patient attendance/voice feedback and doctor report, trend, patient, session, correction, and feedback views through the FastAPI API in `backend/streamlit_app/app.py`.
- [x] T054 [US5] Add audio-duration and mocked Streamlit workflow tests, optional MySQL migration/workflow tests, and setup/backup/deployment instructions in `backend/tests/integration/test_streamlit_audio.py`, `backend/tests/integration/test_streamlit_app.py`, `backend/tests/integration/test_mysql_migrations.py`, `backend/tests/integration/test_mysql_workflow.py`, `README.md`, `docs/operations.md`, `.env.example`, and `specs/001-physio-attendance-tracker/quickstart.md`.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 establishes the workspace; T002, T003, and T004 edit separate files/directories and can then run in parallel.
- **Foundational (Phase 2)**: Depends on Setup. SQLite and authenticated role enforcement block all user stories.
- **User Story 1 (Phase 3)**: Depends on Foundation; provides the session, enrollment, and attendance behavior needed by reports and voice feedback.
- **User Story 2 (Phase 4)**: Depends on US1 attendance/session data for production integration; its report tests can use synthetic fixtures.
- **User Story 3 (Phase 5)**: Depends on the shared user/session/enrollment and attendance models from US1. It does not depend on the report UI.
- **User Story 4 (Phase 6)**: Depends on US1 attendance eligibility and authentication; a fake speech provider enables isolated tests.
- **Polish (Phase 7)**: Depends on the story increments selected for release. Production voice processing additionally depends on clinic privacy approval and an approved provider.
- **MySQL/Streamlit deployment (Phase 8)**: Depends on the existing API workflows from US1–US4. MySQL remains opt-in for the local test workflow unless a fresh disposable MySQL schema is configured.

### User Story Dependencies

- **US1 (P1)**: Starts after Foundation; no other user-story dependency.
- **US2 (P1)**: Uses US1's session/enrollment/attendance data; test independently with synthetic data.
- **US3 (P2)**: Uses Foundation plus US1's session/enrollment/attendance schema; report presentation is not required for its independent test.
- **US4 (P2)**: Uses Foundation plus US1's authenticated patient attendance records; a fake speech provider enables isolated tests.
- **US5 (P1)**: Uses the authenticated API and workflows from US1–US4; the deployed UI keeps all data access behind FastAPI.

### Parallel Opportunities

- Setup tasks T002–T004 edit separate files/directories and can run in parallel after T001.
- In Foundation, database tests can be prepared independently from the frontend shell; auth tests follow the identity migration.
- Within each story, backend and frontend test files (T012–T013, T019–T020, T026–T027, T033–T034) can be written in parallel.
- Cross-story modules can be developed separately after US1 models exist, but database migrations and `backend/app/main.py` router registration must be integrated serially. Only tasks marked `[P]` are guaranteed safe to execute simultaneously.

## Parallel Examples

### User Story 1

```text
Task: T012 API integration tests in backend/tests/integration/test_patient_attendance.py
Task: T013 Patient page tests in frontend/src/pages/PatientAttendance.test.jsx
```

### User Story 2

```text
Task: T019 Weekly report integration tests in backend/tests/integration/test_weekly_report.py
Task: T020 Doctor report page tests in frontend/src/pages/DoctorWeeklyReport.test.jsx
```

### User Story 3

```text
Task: T026 Clinic management integration tests in backend/tests/integration/test_clinic_management.py
Task: T027 Clinic admin page tests in frontend/src/pages/ClinicAdmin.test.jsx
```

### User Story 4

```text
Task: T033 Feedback integration tests in backend/tests/integration/test_session_feedback.py
Task: T034 Voice feedback page tests in frontend/src/pages/SessionFeedback.test.jsx
```

## Implementation Strategy

### Recommended MVP Scope

For a usable clinic pilot, deliver US1 and US2 plus the patient/session roster-management tasks from US3 needed to create accounts and schedule sessions. Full correction/audit administration can follow within US3. Keep US4 behind synthetic-provider testing until the clinic approves voice-data processing, consent language, and the production speech/translation provider.

### Incremental Delivery

1. Complete Setup and Foundation.
2. Deliver US1 patient sign-in, check-in, and personal history; validate independently.
3. Deliver US2 weekly reports and notification-only email; validate with synthetic present/absent/cancelled sessions.
4. Deliver US3 account, session, roster, and correction administration.
5. Deliver US4 voice feedback using a fake provider, then enable a real provider only after clinic approval.
6. Complete backups, full-flow validation, and operational documentation before production use.
7. Deploy the Streamlit UI and FastAPI service separately, initialize a fresh MySQL database, and validate session isolation and workflow parity before clinic use.

## Notes

- [P] means files are independent and can be edited in parallel.
- All behavior tests are written before their story implementation to satisfy the constitution's test-first requirement.
- Data-model field constraints are cited in the task that creates each entity's migration.
- The project directory is not currently a Git repository; branch creation and commit steps are outside this task list.
