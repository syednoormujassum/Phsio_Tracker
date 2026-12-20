# Operations

## Required configuration

Create `backend/.venv` and install `backend/requirements.txt` before using the FastAPI backend. Copy `.env.example` to `.env` for local development; keep this file out of source control. Configure:

- For local development, set `DATABASE_ENGINE=sqlite` and keep `DATABASE_PATH` on a persistent local volume.
- For deployment, set `DATABASE_ENGINE=mysql` and configure `SQL_HOST`, `SQL_PORT`, `SQL_DB`, `SQL_USERNAME`, and `SQL_PASSWORD` only on the FastAPI host. Use MySQL 8.0.16+ and a least-privilege database account.
- On the Streamlit host, set `STREAMLIT_API_BASE_URL` to the FastAPI API base URL ending in `/api`. Do not put database credentials on the Streamlit host.
- Set API `APP_BASE_URL` to the public Streamlit URL in deployment so weekly email links return to the correct UI.
- `SESSION_SECRET` with at least 32 random characters; rotate it by invalidating all active sessions.
- `CLINIC_NAME`, `CLINIC_TIME_ZONE` (IANA name), and `DOCTOR_EMAIL`.
- `DOCTOR_BOOTSTRAP_EMAIL` and `DOCTOR_BOOTSTRAP_PASSWORD` only for the one-time bootstrap command.
- SMTP values before expecting weekly notifications.
- Keep `SPEECH_PROVIDER=disabled` until the clinic approves voice processing. To enable it, set `SPEECH_PROVIDER=litellm`, `LITELLM_BASE_URL`, `LITELLM_API_KEY`, and `LITELLM_MODEL`. The default model alias is `gpt-6.3-astra`; configure the LiteLLM deployment to map that alias to OpenAI's model and allow the `/v1/responses` endpoint. The app's key must be a LiteLLM gateway key; keep the OpenAI key inside the gateway. Use HTTPS for a remote gateway in production.

Run `npm run db:migrate` before starting the API. With MySQL selected, this applies the MySQL migration set and fails explicitly if the configured service is unavailable; it never falls back to SQLite. Run `npm run db:bootstrap` once to create the initial doctor when no doctor account exists. The command refuses weak bootstrap passwords and never changes an existing doctor password. Remove bootstrap credentials from the environment after first use.

## SQLite backup and restore

Use `npm run db:backup` to create a SQLite-consistent backup. Do not copy only the main database file while WAL writes are active. Store backups with access controls separate from the application host and test restoring them into a disposable database before production use. To restore, stop the API, make a separate backup of the current database, then run `npm run db:restore -- /path/to/attendance-backup.sqlite`. The command validates SQLite integrity, required tables, and foreign keys before replacing the configured database.

## Weekly report monitoring

The API checks the previous clinic week every 15 minutes. It waits until Monday 08:00 clinic-local time, then catches up after restarts if needed. Run a single API process for this in-process scheduler. Report generation and notification statuses are recorded independently. SMTP failures leave the report available behind authentication and are visible as `emailStatus: failed`; delivery is retried on the next scheduled check.

## Voice processing gate

Audio upload requires patient consent and a session attendance record. The backend makes one `/v1/responses` request with `store: false`; it does not persist or cache audio, transcripts, or translations. Configure LiteLLM and downstream provider logging/caching to exclude request and response bodies, and verify applicable retention and regional-processing terms before enabling real recordings. The default speech processor is disabled.

The API enforces 3 gateway-bound requests per patient per rolling 5 minutes and 10 per rolling 24 hours across sessions, devices, and restarts. Dispatched failures count; rejected requests do not. Rate-limit storage contains only patient ID and dispatch time, and expired rows are purged during request handling and by the periodic cleanup task. Doctors can inspect cached, non-sensitive model availability metadata at `/api/speech/provider-metadata`; the in-memory cache expires after 5 minutes.

## Deployment

Use HTTPS in production and set `APP_ENV=production` so session cookies are Secure. Keep one FastAPI instance for the in-process report scheduler. SQLite is local-only; MySQL is the deployed database.

## MySQL and Streamlit deployment

Self-host Streamlit as a separate service that calls FastAPI over HTTPS. FastAPI owns MySQL access and credentials; Streamlit holds a separate HTTP client and cookie jar per signed-in session and never connects to MySQL. Logout or API session expiry clears the Streamlit-held client. Start with a fresh MySQL database initialized by migrations; transferring SQLite records is not included.

The CLI SQLite backup/restore commands reject MySQL deployments. Configure managed MySQL backups or use MySQL-native backup tooling, store backups separately from the API host, and test restoration before production use.
