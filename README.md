# Physio Session Attendance Tracker

Clinic attendance app with a self-hosted Streamlit deployment UI, a separate FastAPI service, and MySQL in deployment. The existing React UI and SQLite database remain available for local development.

## Local development

1. Use Python 3.12+ and Node.js LTS. Create `backend/.venv` with `python3 -m venv backend/.venv`, then install Python packages with `backend/.venv/bin/python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt`.
2. Run `npm install` at the project root for the React app and development scripts.
3. Copy `.env.example` to `.env`; set a unique `SESSION_SECRET` and local bootstrap doctor email/password. Never commit `.env`.
4. Run `npm run db:migrate` and `npm run db:bootstrap`.
5. Start both apps with `npm run dev`. The API listens on port 3000 and Vite serves port 5173.
6. Sign in with the bootstrap doctor, create patient accounts and sessions, then check in using a patient account.

The bootstrap command creates the first doctor only when the doctor table is empty. The doctor provides each patient's temporary password through a clinic-approved channel. Set `CLINIC_TIME_ZONE` to the clinic's IANA time-zone name.

Voice processing is implemented through the server-side LiteLLM Responses API and defaults to the OpenAI `gpt-6.3-astra` model alias. It remains disabled by default. Enable it only after configuring the gateway URL, gateway key, and model alias in `.env`, and after clinic approval of the provider, data handling, and consent notice. The browser sends no credentials; each consented recording uses one gateway request with provider-side storage disabled. Audio and voice results are never cached. The app limits each patient to 3 gateway requests per rolling 5 minutes and 10 per rolling 24 hours; only non-sensitive model-list metadata can be cached for up to 5 minutes. The doctor-only `/api/speech/provider-metadata` endpoint can verify the configured model alias.

## Checks

- `npm test` runs the frontend and FastAPI integration suites.
- `npm run test:e2e` runs cross-story API integration tests with an isolated SQLite database.
- `npm run db:migrate` applies migrations for the selected `DATABASE_ENGINE`.
- `npm run db:backup` creates a SQLite-consistent backup (SQLite only).
- `npm run db:restore -- /path/to/attendance-backup.sqlite` validates and restores a SQLite backup while the API is stopped.

See [quickstart.md](specs/001-physio-attendance-tracker/quickstart.md) and [docs/operations.md](docs/operations.md) for the pilot walkthrough and operational safeguards.

## MySQL and Streamlit deployment

MySQL selection and migrations are implemented in FastAPI, and the self-hosted Streamlit UI calls the API without direct database access. Install the UI dependencies with `backend/.venv/bin/python -m pip install -r backend/streamlit_app/requirements.txt`, then run `cd backend && .venv/bin/streamlit run streamlit_app/app.py`. Set `STREAMLIT_API_BASE_URL` on the Streamlit host to the FastAPI `/api` URL. Set `DATABASE_ENGINE=mysql` and the `SQL_*` values only on the FastAPI host; use a fresh MySQL database and do not migrate existing SQLite records. For weekly email links, set the API's `APP_BASE_URL` to the public Streamlit URL. SQLite and the React UI remain the local development path.

The database migration and CLI tools require MySQL 8.0.16 or later. MySQL backups are not produced by the SQLite backup command; use managed backups or MySQL-native tooling.
