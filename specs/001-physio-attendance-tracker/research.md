# Research: Physio Session Attendance Tracker

**Date**: 2026-12-19

## Decisions

### Application stack

- **Decision**: Use a self-hosted Streamlit application as the deployed MVP UI and retain Python 3.12+ with FastAPI as a separately hosted API. Keep the existing React/Vite client only as an optional local/legacy interface during transition.
- **Rationale**: This follows the user's selected self-hosted Streamlit target without moving authentication, authorization, database credentials, or scheduled reporting out of the API. The Streamlit server calls FastAPI over HTTP and keeps an isolated API client for each user session.
- **Alternatives considered**: A browser-only app was rejected because it cannot safely own shared clinic data, authorization, database access, or report delivery. Node.js/Express is not selected because the user explicitly requested FastAPI. The existing React/Vite client remains optional for local/legacy use; the deployed UI is Streamlit.

### Python dependencies and testing

- **Decision**: Use FastAPI and Uvicorn for the API, Streamlit for the deployed UI, `python-multipart` for consent-gated audio uploads, `pwdlib[argon2]` for password hashing, and PyMySQL behind a small database connection adapter. Keep SQLite as the local/test backend. Install Python dependencies in isolated environments. Use pytest and FastAPI `TestClient` backed by httpx; parse the shared OpenAPI YAML contract with PyYAML.
- **Rationale**: FastAPI supports typed request validation, dependency-based authorization, and an OpenAPI contract. Its upload documentation requires `python-multipart`; its security tutorial recommends `pwdlib` with Argon2; its testing documentation uses pytest and HTTPX/TestClient. SQLite's standard-library driver keeps local tests lightweight, while PyMySQL supports server-side MySQL access without changing the existing service-layer query interface.
- **Alternatives considered**: Installing dependencies globally or committing a virtual environment was rejected; Python's official documentation describes virtual environments as isolated, disposable, and not suitable for source control. A separate queue/database service is not justified for the single-instance MVP.

### Database engines

- **Decision**: Use MySQL 8.0.16+ for the deployed MVP and retain SQLite for local development and automated tests. Select the backend explicitly through `DATABASE_ENGINE`; maintain equivalent schemas and migrations for both engines. Start the deployed MySQL database fresh.
- **Rationale**: The user selected MySQL for deployment while preserving SQLite's convenient local test workflow. MySQL credentials stay on the FastAPI host; Streamlit calls the API and has no direct database connection. A failed MySQL connection must fail clearly and must not silently create or use an SQLite database.
- **Alternatives considered**: Migrating existing SQLite patient and attendance data is out of scope for this increment. A one-time data migration can be specified separately if existing records need to be preserved.
- **Operational constraint**: Configure MySQL host and port (default `127.0.0.1:3306`), database name, username, and password in the FastAPI service environment or secrets store. Use a least-privilege database account. Keep SQLite files on local storage and use SQLite-consistent backups only for local/test instances.

### Streamlit and FastAPI deployment

- **Decision**: Self-host Streamlit as the deployed UI and host FastAPI separately. The Streamlit server calls the existing authenticated API using a configured API base URL; it never connects to MySQL directly.
- **Rationale**: This preserves the FastAPI service as the single authority for authentication, access control, workflows, and persistence while meeting the requested Streamlit deployment target.
- **Session isolation**: Use a per-Streamlit-user HTTP client and cookie jar, never a process-global authenticated client. Clear it on logout or backend session expiry. Keep MySQL credentials on FastAPI only; Streamlit configuration contains the API base URL and UI settings.
- **Deployment constraint**: Use HTTPS between users and Streamlit and for Streamlit-to-FastAPI traffic. Keep one FastAPI instance for the in-process weekly report scheduler unless scheduling is separately redesigned.

### Voice capture and multilingual transcription

- **Decision**: Capture short audio in the browser with `getUserMedia()` and `MediaRecorder`, upload it over HTTPS to the backend for processing, and return a temporary source-language transcript plus English text for the patient to review. Persist only patient-confirmed English text and the source-language code. Do not retain audio or temporary transcripts.
- **Rationale**: `getUserMedia()` requires a secure context and user permission; `MediaRecorder` is widely available for recording in current browsers. Browser speech-recognition APIs do not provide a dependable, uniform privacy and language-support contract across browsers, so browser capture with server-side processing is the more predictable interface.
- **Alternatives considered**: Browser speech recognition was rejected as the primary path because behavior, supported languages, and audio processing vary by browser. Self-hosting speech recognition and translation would reduce external data processing but adds model hosting, compute, and operational complexity outside the simple MVP.

### LiteLLM gateway and OpenAI audio understanding

- **Decision**: Use LiteLLM as the server-side gateway to OpenAI. For each consented recording, send one inline-audio request through the Responses API to the configurable `gpt-6.3-astra` model alias. Require the model to return the source-language transcript and English translation together; do not make a separate translation request.
- **Rationale**: The OpenAI Audio Understanding guide documents inline audio input and text output through the Responses API, including browser-relevant formats such as WebM. LiteLLM documents a compatible `/responses` endpoint. This keeps gateway credentials out of the browser and allows the existing patient review step; only confirmed English text and the source-language code are persisted.
- **Alternatives considered**: A two-stage speech-to-text then LLM translation workflow is not selected. Browser speech recognition remains unsuitable as the primary path because support and processing behavior vary by browser. Self-hosting remains out of scope for the MVP.
- **Implementation gate**: Validate that the selected LiteLLM deployment supports `/v1/responses`, maps the configured alias to the intended OpenAI model, and provides acceptable Urdu, Hindi, and English quality. Treat LiteLLM routing and documented audio input as technical capability, not proof of clinical translation accuracy or privacy approval.
- **Privacy and quality gates**: Confirm the LiteLLM deployment and OpenAI model's data region, retention and logging behavior, and applicable data-processing terms. Require clinic approval before real patient audio is sent. Evaluate representative, consented synthetic/test recordings with bilingual reviewers; do not assume language support guarantees accuracy for every accent or recording condition.
- **Rate-limit decision**: Allow at most 3 gateway-bound requests per authenticated patient in any rolling 5-minute window and 10 in any rolling 24-hour window, across sessions, devices, and API restarts. Count requests once dispatched to the gateway, including requests that later fail; reject over-limit requests before dispatch and return a retry time. Keep only patient identifiers and dispatch timestamps, deleting rate-limit records after 24 hours.
- **Caching decision**: Do not cache audio, transcripts, translations, or patient-specific request/response data. Permit only non-sensitive gateway/model metadata, with a maximum 5-minute TTL. Disable request/response caching for voice payloads at the application, LiteLLM gateway, and downstream provider wherever those controls are available.

### Voice recording lifecycle

- **Decision**: Keep the browser recording in memory only until upload; stream or hold it only for the duration required to process the transcription; exclude audio, source transcripts, and feedback text from application and provider request logs. Delete temporary buffers after success, failure, or cancellation.
- **Rationale**: Feedback may include sensitive health context. Patient review, data minimization, and short-lived processing reduce unnecessary exposure.
- **Alternatives considered**: Saving audio for future review conflicts with the feature's no-audio-retention requirement and increases privacy risk.

### Weekly reports and database operation

- **Decision**: Run weekly generation in the single backend process with an idempotent database record keyed by clinic-local Monday. On startup and at the scheduled Monday time, close eligible past sessions and ensure a report exists. Keep report details in the authenticated app; send a notification-only email.
- **Rationale**: The MVP has one clinic and one FastAPI instance. A unique week key, transaction, and retryable email status prevent duplicate reports and make missed runs recoverable without a separate queue or service. These semantics must be preserved by both SQLite and MySQL implementations.
- **Alternatives considered**: A separate queue/worker and distributed scheduler would add deployment and synchronization complexity that is not justified for the MVP. Move to a dedicated scheduler if the app later runs multiple instances.

## Source References

- [SQLite: Appropriate Uses For SQLite](https://www.sqlite.org/whentouse.html) — background for retaining SQLite for local development and tests.
- [SQLite: Write-Ahead Logging](https://www.sqlite.org/wal.html) — documents WAL concurrency benefits and the same-host limitation; relevant to local SQLite use only.
- [Python `venv` documentation](https://docs.python.org/3/library/venv.html) — describes isolated, disposable virtual environments and the `python -m venv` workflow.
- [FastAPI: Request Files](https://fastapi.tiangolo.com/tutorial/request-files/) — documents `UploadFile`, form-data upload requirements, and `python-multipart`.
- [FastAPI: OAuth2 with Password and Hashing](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) — recommends `pwdlib[argon2]` for password hashing.
- [FastAPI: Testing](https://fastapi.tiangolo.com/tutorial/testing/) — documents pytest-style testing with `TestClient` and HTTPX.
- [OpenAI: Audio Understanding](https://developers.openai.com/api/docs/guides/audio-understanding/) — documents inline audio input, text output, and supported formats for the Responses API.
- [LiteLLM: Responses API](https://docs.litellm.ai/docs/response_api) — documents LiteLLM's OpenAI-compatible `/responses` endpoint.
- User decision: deployed storage is MySQL, SQLite remains for development/tests, existing SQLite data is not migrated, and the self-hosted Streamlit UI calls a separate FastAPI deployment.
- User decision: use LiteLLM to route each recording in one request to an OpenAI multilingual GPT model. The implementation defaults to `gpt-6.3-astra`; the deployment alias is configurable and still requires capability, privacy, and quality validation.
- [MDN: MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) — documents microphone permission and secure-context requirements.
- [MDN: MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder) — documents browser media recording and broad availability.
- [FastAPI: Security](https://fastapi.tiangolo.com/tutorial/security/) — describes standard security schemes and OpenAPI integration.

## Production Decisions Still Gated

- Validate the configured OpenAI model through LiteLLM for Urdu, Hindi, and English; confirm the clinic's jurisdiction, privacy obligations, consent wording, and approval of the gateway and OpenAI processing terms before enabling real patient voice submissions.
- Choose the production email delivery service and verify that it receives only the doctor notification link, not patient names or attendance details.
- Select the clinic's IANA time zone and validate weekly boundary behavior, including daylight-saving transitions where applicable.
