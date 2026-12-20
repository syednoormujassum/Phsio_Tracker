# Quickstart: Physio Session Attendance Tracker

This guide covers the local React/SQLite workflow and the deployed Streamlit/MySQL workflow.

## Prerequisites

- Python 3.12+ and Node.js LTS with npm
- A modern browser; HTTPS or localhost is required for microphone access
- Clinic configuration for its IANA time zone and doctor email
- Voice processing is implemented but disabled by default until the clinic approves the LiteLLM route, OpenAI processing terms, model quality, and consent notice

## Local Setup

1. Create and activate the backend environment: `python3 -m venv backend/.venv`, then `source backend/.venv/bin/activate`.
2. Install backend packages only in the virtual environment: `python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt`.
3. Install frontend packages from the project root with `npm install`.
4. Copy `.env.example` to `.env`; configure `DATABASE_PATH`, `CLINIC_NAME`, `CLINIC_TIME_ZONE`, a random `SESSION_SECRET` of at least 32 characters, `DOCTOR_BOOTSTRAP_EMAIL`, and a strong `DOCTOR_BOOTSTRAP_PASSWORD`. Never commit `.env`.
5. Apply migrations with `npm run db:migrate`, then create the initial doctor once with `npm run db:bootstrap`.
6. Start the app with `npm run dev`, or run the API from `backend/` using `.venv/bin/python -m app.main` and the frontend using `npm run dev --workspace frontend`.
7. Sign in as the bootstrapped doctor, create a synthetic patient, schedule a session, and enroll the patient.

The backend requirements declare the Python dependencies; the ignored `backend/.venv/` can be recreated at any time using the commands above. SQLite itself uses Python's standard library.

## Validation Scenarios

### Patient attendance

1. Sign in as the synthetic patient and open an enrolled active session during its check-in window.
2. Check in and verify the session appears as present with the local session time.
3. Repeat the check-in and verify no second record is created.
4. Try an unenrolled or closed session and verify an explanatory rejection.
5. Sign in as a different synthetic patient and verify the first patient's history is not accessible.

### Doctor weekly report

1. Create a test week with a present patient, an enrolled patient who does not check in, and a cancelled session.
2. Advance the test clock past the session end and run the report-generation test or wait for the scheduled weekly report.
3. Verify present and absent totals, cancelled-session exclusion, Monday-to-Sunday boundaries, and clinic-local time.
4. Verify the email contains only a sign-in link, and test retry after a simulated email failure.
5. Correct a status with a reason and verify the report updates and the audit history retains the change.

### Voice feedback

1. Configure a LiteLLM deployment with the `gpt-6.3-astra` model alias, set `SPEECH_PROVIDER=litellm`, `LITELLM_BASE_URL`, `LITELLM_API_KEY`, and `LITELLM_MODEL`, and restart the API. Keep the OpenAI key in LiteLLM, not the application environment.
2. Use synthetic short audio samples in Urdu, Hindi, and English, with explicit test consent.
3. Verify the patient sees a notice about external audio processing and consents before the recording is uploaded.
4. Verify each recording produces exactly one request to the configured LiteLLM route and returns a source-language transcript plus English text for patient review.
5. Correct or cancel a draft and verify no feedback record is saved until confirmation.
6. Submit confirmed English text and verify the doctor can read it while no audio or source transcript remains in storage or logs.
7. Simulate denied microphone access, missing gateway configuration, model/provider errors, timeouts, and malformed responses; verify clear retry/cancel behavior and no success-shaped fallback.
8. Verify the 3-requests-per-5-minutes and 10-requests-per-24-hours patient limits across sessions and API restarts, including `Retry-After` and no gateway call after the limit is reached.
9. Verify audio, transcripts, translations, and patient-specific requests are never cached; only non-sensitive provider/model metadata may use a cache with a maximum 5-minute TTL.

Use synthetic recordings and a mocked LiteLLM endpoint in automated tests. Do not enable real patient processing before the clinic completes its privacy and quality review.

## Test Commands

The implementation should provide scripts equivalent to:

- `npm test --workspace frontend` for UI tests.
- `cd backend && .venv/bin/pytest` for API, SQLite, scheduler, and contract tests.
- `cd backend && .venv/bin/pytest tests/integration/test_attendance_e2e.py` for the synthetic end-to-end flow.
- `npm run db:migrate` against a local SQLite database.
- `npm run db:backup` and `npm run db:restore -- /path/to/backup.sqlite` for SQLite backup/restore verification.

Expected outcome: all tests pass, no test uses real patient data, and the synthetic walkthrough demonstrates patient-scoped access, accurate weekly status, correct failure handling, and patient-confirmed English feedback.

## MySQL and Streamlit Deployment

The deployment uses a self-hosted Streamlit UI and a separately hosted FastAPI API. The API uses a fresh MySQL database; the Streamlit server calls FastAPI through `STREAMLIT_API_BASE_URL` and never connects directly to MySQL. Keep MySQL credentials only in the FastAPI host's secret environment, and configure the Streamlit host with only the API base URL and UI-specific settings.

1. Prepare an empty MySQL 8.0.16+ database and a least-privilege application user.
2. On the FastAPI host, configure `DATABASE_ENGINE=mysql`, `SQL_HOST`, `SQL_PORT`, `SQL_DB`, `SQL_USERNAME`, and `SQL_PASSWORD`. Also configure the clinic, session-secret, mail, and approved voice-provider settings as needed. Set `APP_BASE_URL` to the public Streamlit URL so weekly notification links lead to the deployed UI.
3. Install API dependencies in the backend virtual environment and apply migrations with `cd backend && .venv/bin/python -m app.cli migrate`. Run `cd backend && .venv/bin/python -m app.cli bootstrap` once to create the doctor.
4. Start one FastAPI instance with `cd backend && .venv/bin/python -m app.main`. Keep one instance while the in-process weekly report scheduler is in use.
5. On the Streamlit host, install `backend/streamlit_app/requirements.txt` in an isolated Python environment. Set `STREAMLIT_API_BASE_URL` to the FastAPI API base URL, ending in `/api`, and set `APP_ENV=production` when serving production traffic over HTTPS.
6. From `backend/`, run `.venv/bin/streamlit run streamlit_app/app.py` (or configure the host to run the same entry point). Verify sign-in separately as a doctor and patient, including check-in, attendance history, reports, patient/session administration, corrections, and feedback.

For local development and tests, use `DATABASE_ENGINE=sqlite` with `DATABASE_PATH` and the existing React client. The first MySQL deployment starts with a fresh schema; transferring existing SQLite records is out of scope. `npm run db:backup` and `npm run db:restore` are SQLite-only; use managed MySQL backups or MySQL-native tooling for deployment.
