# Implementation Plan: Physio Session Attendance Tracker

**Branch**: `001-physio-attendance-tracker` (no Git branch is available in this workspace) | **Date**: 2026-12-19 | **Spec**: [spec.md](./spec.md)

## Summary

Build a responsive app for one physiotherapy clinic. Patients sign in, check into enrolled sessions, review their own attendance, and submit optional voice feedback in Urdu, Hindi, or English for review as English text. The doctor manages patients and sessions, corrects attendance with an audit trail, reviews attendance patterns, and receives a weekly email notification linking to the secure report. The deployed MVP uses a self-hosted Streamlit UI and a separately hosted FastAPI backend with MySQL; SQLite remains available for local development and automated tests. Keep the visual design calm and simple, with a restrained teal accent, neutral backgrounds, and accessible contrast.

## Technical Context

**Language/Version**: Python 3.12+ for Streamlit and FastAPI; the existing JavaScript React/Vite client may remain as a local/legacy interface during the MVP transition

**Primary Dependencies**: Streamlit, FastAPI, Uvicorn, PyMySQL, pytest, httpx, and PyYAML; SQLite remains the local test database. Voice feedback uses a server-side LiteLLM Responses API route to OpenAI `gpt-6.3-astra` by default; the gateway model alias remains configurable and must be validated for clinic-approved language quality and privacy.

**Storage**: MySQL for deployment and SQLite for local development/tests, selected explicitly through `DATABASE_ENGINE`; versioned migrations for both engines and engine-appropriate backups

**Testing**: Streamlit workflow tests; pytest + FastAPI TestClient/httpx for API integration and PyYAML for OpenAPI contract checks; API tests against SQLite plus integration tests against an isolated MySQL database

**Target Platform**: Self-hosted Streamlit UI and separately hosted FastAPI API communicating over HTTPS; MySQL is reachable by the API host on a private/trusted network

**Project Type**: Web application with a Streamlit frontend and separate FastAPI backend; the existing React frontend is not required for deployment

**Performance Goals**: Attendance and dashboard requests p95 under 500 ms on the MVP host, excluding speech-provider latency; weekly report available by 08:00 clinic local time

**Constraints**: Single clinic and one doctor role for MVP; one FastAPI instance for the in-process report scheduler; MySQL in deployment and SQLite only for local/test use; no silent database fallback; Python dependencies isolated in virtual environments; UTC timestamps with clinic time-zone display; never include attendance details in email; do not retain raw feedback audio; no browser-side/database secrets; no patient payloads or audio in logs

**Scale/Scope**: One clinic, doctor-managed patient accounts, scheduled session occurrences, attendance history and weekly reports, optional Urdu/Hindi/English voice feedback; low concurrency, no multi-clinic or horizontal-scaling requirement

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Design Gate

- **Accuracy and reliability**: PASS — enforce unique enrollment/attendance constraints, transactional check-in and report operations, explicit failure status, and idempotent weekly generation.
- **Test-first development**: PASS — define behavior-focused tests before each implementation slice; test rejection, duplicate, privacy, and report edge cases.
- **Data privacy and access control**: PASS — role-scoped endpoints, patient ownership checks, secure sessions over HTTPS, least-privilege storage, and no attendance details in email. Voice audio is processed transiently and never retained.
- **Integration and contract testing**: PASS — test API contracts and exercise SQLite, email, scheduling, and speech-processing boundaries with success and failure cases.
- **Simplicity and maintainability**: PASS — one Streamlit UI, one FastAPI API, and one selected database per environment; retain a single FastAPI instance for scheduled reports and avoid direct database access from the UI.
- **Data and operations**: PASS — use versioned migrations, persistent storage, routine backups, and a documented restore check before production use.

### Post-Design Gate

- PASS — the selected deployment keeps one FastAPI instance for the in-process scheduler while separating the Streamlit UI. Speech and email providers remain server-side integrations; provider approval, retention terms, and clinic privacy obligations must be verified before production configuration.

## Project Structure

### Documentation (this feature)

```text
specs/001-physio-attendance-tracker/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    └── openapi.yaml
```

### Source Code (repository root)

```text
backend/
├── .venv/                    # local only; never committed
├── requirements.txt
├── requirements-dev.txt
├── streamlit_app/
│   ├── app.py                # self-hosted UI; calls FastAPI only
│   ├── api_client.py
│   └── requirements.txt
├── app/
│   ├── api/
│   ├── auth/
│   ├── core/
│   ├── db/
│   │   └── migrations/
│   ├── jobs/
│   ├── services/
│   └── main.py
└── tests/
    ├── contract/
    ├── integration/
    └── unit/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   ├── services/
│   └── styles/
└── tests/
    ├── integration/
    └── unit/
```

**Structure Decision**: Keep `backend/` as the FastAPI service, add a Streamlit app as the deployed UI, and retain `frontend/` only as an optional existing React interface during transition. The Streamlit server calls the FastAPI API over HTTP using an isolated API client per user session; it does not import backend database code or connect to MySQL. The backend owns authentication, selected-engine database access, migrations, report scheduling, email delivery, and speech/translation integration. Keep Python dependencies isolated in virtual environments and do not install project packages globally.

## Implementation Decisions and Boundaries

- Use individual scheduled session occurrences in the MVP; the doctor creates each occurrence and its patient roster. Recurring-series management is not required by the current specification.
- Select `DATABASE_ENGINE=sqlite` for local development/tests and `DATABASE_ENGINE=mysql` for deployment. Use PyMySQL behind the database adapter and engine-specific migrations that preserve existing transaction, foreign-key, uniqueness, UTC timestamp, and reporting semantics. Require MySQL 8.0.16+ for expression defaults and enforced check constraints. Do not silently fall back to SQLite when MySQL is selected. Begin with a fresh MySQL schema; importing existing SQLite data is out of scope.
- Keep MySQL credentials on the FastAPI host only. The Streamlit server receives an API base URL and UI settings, and forwards user-authenticated requests to FastAPI without sharing session clients between users.
- Use FastAPI dependency injection for authentication and role checks. Persist opaque server-side sessions as hashes; use Argon2 password hashing through `pwdlib[argon2]`. Configure CORS only for the frontend origin and protect cookie-authenticated mutations with same-site cookies and origin validation.
- Use a FastAPI lifespan-managed, single-process scheduler to recover the prior clinic week and generate the weekly report after 08:00 local time. No distributed scheduler is required for the single-instance MVP.
- A patient may check in once per enrollment. Mark absences only after the session ends; cancelled sessions do not create absences. Keep historical enrollments so later roster changes cannot erase past reports.
- Generate the weekly report for the previous Monday-through-Sunday period in the clinic time zone. Make the job idempotent and recover missed runs after service restarts.
- Keep report details in the authenticated app; email is only a notification link.
- Process voice input through a server-side LiteLLM gateway integration routed to OpenAI. After explicit patient consent, send one inline audio request to the configurable `gpt-6.3-astra` model alias using the Responses API and require a source-language transcript and English translation together. Limit each authenticated patient to 3 gateway-bound requests per rolling 5 minutes and 10 per rolling 24 hours, across sessions, devices, and API restarts; retain only patient identifiers and dispatch timestamps for up to 24 hours. Do not cache audio, transcripts, translations, or patient-specific request/response data; non-sensitive gateway model metadata may be cached for at most 5 minutes. Keep the gateway URL, credentials, and model route server-side; do not retain audio or put it in logs. Require patient review and confirmation before retaining English feedback. Keep processing disabled until the route's Urdu/Hindi quality, data-processing terms, region, and privacy requirements are validated and approved by the clinic.
- Use an in-app error state for report, email, microphone, transcription, and translation failures; never treat a failure as successful attendance or feedback.

## Complexity Tracking

No constitution violations. Streamlit and FastAPI remain separate so the API owns authorization and MySQL access while the UI can be deployed independently. SQLite remains a lightweight local/test option; deployed MySQL access stays behind the API. The existing React app is not part of the Streamlit deployment path.
