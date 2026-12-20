# Feature Specification: Physio Session Attendance Tracker

**Feature Branch**: `not created (workspace is not a Git repository)`

**Created**: 2026-12-19

**Updated**: 2026-12-20

**Status**: Draft

**Input**: User description: "I want a web app where we are building a attendance tracker for a physio session, where patients will go and login there attendance. This will help the doctor track the patients who are regular to the session and also needs to generate the report automatically to doctor weekly who are present who are absent." Voice feedback update: use LiteLLM to route a single audio request to an OpenAI multilingual GPT model that returns source-language text and English translation. Deployment update: support MySQL for deployment while retaining SQLite for local development/tests, and use a self-hosted Streamlit UI that calls the separately hosted FastAPI API.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Patient Checks In to a Session (Priority: P1)

A registered patient signs in and records their attendance for a scheduled physiotherapy session. The patient can confirm that their check-in was recorded and review their own attendance history.

**Why this priority**: Reliable patient check-ins are the source of attendance information and the foundation for tracking participation.

**Independent Test**: With a registered patient and scheduled session, verify the patient can sign in, check in once, and see the recorded attendance without accessing another patient's information.

**Acceptance Scenarios**:

1. **Given** a registered patient with an upcoming, active session, **When** they sign in and check in, **Then** the session is recorded as present with the check-in time and shown in their history.
2. **Given** a patient has already checked in to a session, **When** they attempt to check in again, **Then** the system keeps one attendance record and explains that attendance is already recorded.
3. **Given** a patient is not enrolled in a session or the check-in period has ended, **When** they attempt to check in, **Then** the system does not record attendance and explains why.
4. **Given** a patient views attendance history, **When** the history is displayed, **Then** it contains only that patient's records.

---

### User Story 2 - Doctor Reviews Weekly Attendance (Priority: P1)

The doctor receives an automatically prepared weekly summary of scheduled sessions, showing who attended and who was absent, and can review attendance patterns to identify patients who may need follow-up.

**Why this priority**: Weekly visibility into attendance is the primary outcome requested for the doctor.

**Independent Test**: For a completed week containing attended, unattended, and cancelled sessions, verify the weekly report lists each enrolled patient with the correct status and excludes cancelled sessions.

**Acceptance Scenarios**:

1. **Given** the previous clinic week has ended, **When** the weekly reporting time arrives, **Then** a report is prepared for each scheduled, non-cancelled session and is available to the doctor.
2. **Given** a patient checked in to a session, **When** the doctor views that week's report, **Then** the patient is listed as present.
3. **Given** an enrolled patient did not check in and the session was not cancelled, **When** the doctor views that week's report, **Then** the patient is listed as absent.
4. **Given** the weekly report is ready, **When** it is delivered, **Then** the doctor receives an email notification that directs them to sign in to view the report, without attendance details in the email.
5. **Given** the doctor reviews attendance patterns, **When** they select a patient and date range, **Then** they can see that patient's session count, present and absent counts, and attendance rate for that range.

---

### User Story 3 - Doctor Maintains Patients and Sessions (Priority: P2)

The doctor creates and maintains patient accounts, enrolls patients in sessions, and manages the clinic's session schedule so patients can check in and reports can determine absences correctly.

**Why this priority**: The app needs an accurate patient roster and schedule to validate check-ins and distinguish an absence from a cancelled session.

**Independent Test**: As the doctor, create a patient, schedule a session, enroll the patient, and verify those details are reflected in the patient's available check-ins and the doctor's session roster.

**Acceptance Scenarios**:

1. **Given** the doctor is signed in, **When** they add a patient and activate the patient's account, **Then** the patient can sign in using the account access instructions provided by the clinic.
2. **Given** the doctor creates or updates a session, **When** they add or remove enrolled patients, **Then** the session roster reflects the change and is used to determine who may check in.
3. **Given** a session is cancelled, **When** the doctor marks it cancelled, **Then** enrolled patients are not counted as absent for that session.
4. **Given** a recorded attendance entry needs correction, **When** the doctor changes its status and provides a reason, **Then** the corrected status is reflected in reports and the change is traceable.

---

### User Story 4 - Patient Submits Voice Feedback (Priority: P2)

A patient records feedback about a physiotherapy session in Urdu, Hindi, or English. After consent, the app sends the audio once through LiteLLM's Responses API to a configured OpenAI GPT model (default alias `gpt-6.3-astra`), which returns the source-language transcript and English translation. The patient reviews the recognized speech and English text before submitting it for the doctor to read.

**Why this priority**: Patients can share useful feedback in a language they are comfortable speaking, while the doctor receives readable English text.

**Independent Test**: Using a patient account and a completed session, submit synthetic Urdu, Hindi, and English audio through a test LiteLLM gateway route; verify one gateway request per allowed recording, patient review of both text fields, confirmed English feedback for the doctor, and no retained or cached voice content. Verify that missing gateway configuration, gateway failures, and rate-limit rejections do not produce a draft or saved feedback.

**Acceptance Scenarios**:

1. **Given** a signed-in patient attended a session and consented to external processing, **When** they record feedback in Urdu or Hindi, **Then** one request is sent to the configured LiteLLM gateway route and the app shows the recognized text in that language and its English translation before submission.
2. **Given** a signed-in patient attended a session and consented to external processing, **When** they record feedback in English, **Then** one request is sent to the configured LiteLLM gateway route and the app shows the English transcription before submission.
3. **Given** a patient reviews the recognized text and English result, **When** they confirm and submit, **Then** the feedback is linked to that patient and session and the doctor can read the English text.
4. **Given** the transcription or translation is inaccurate, **When** the patient reviews it, **Then** they can correct the text or discard the draft before it is sent to the doctor.
5. **Given** the patient denies microphone access or speech cannot be recognized or translated, **When** they try to record feedback, **Then** the app explains the problem and allows them to retry or cancel without submitting incomplete feedback.
6. **Given** a doctor views submitted feedback, **When** the feedback is displayed, **Then** the doctor sees the English text and its session context but cannot access the original audio.
7. **Given** the patient is about to send a recording to a speech processor, **When** they review the processing notice, **Then** the app requires their affirmative consent before any audio is uploaded.
8. **Given** the LiteLLM gateway or its configured model is unavailable, times out, or returns an invalid response, **When** the patient submits a recording, **Then** the app shows a retryable error and saves no feedback.
9. **Given** the LiteLLM gateway is not configured or voice processing is disabled, **When** a patient opens voice feedback, **Then** the app clearly explains that recording is unavailable and does not return mock or success-shaped translation results.
10. **Given** a patient has reached the voice-processing request limit, **When** they try to send another recording, **Then** the app rejects it with a retry time and sends no request to LiteLLM.
11. **Given** the gateway or application caches are enabled, **When** voice audio or a voice-processing response is handled, **Then** audio, transcripts, translations, and patient-specific request/response data are not cached.

---

### User Story 5 - Clinic Operator Deploys the MVP with MySQL and Streamlit (Priority: P1)

A clinic operator configures a fresh MySQL database for the deployed FastAPI service and deploys a self-hosted Streamlit interface that uses the FastAPI API. SQLite remains available for local development and automated tests. The Streamlit UI supports the existing doctor and patient workflows without connecting directly to MySQL.

**Why this priority**: The operator needs to test the MVP in the requested deployment environment with the intended client/server database while preserving lightweight local development.

**Independent Test**: Start the FastAPI service with `DATABASE_ENGINE=mysql` against a fresh, isolated MySQL database, apply migrations, and run the attendance/report/feedback API scenarios. Start the Streamlit UI with its API base URL pointed at that service and verify doctor and patient workflows, session isolation, and logout. Run the existing SQLite test suite separately. Verify a database connection or migration failure is surfaced and never falls back to SQLite.

**Acceptance Scenarios**:

1. **Given** the API is configured for MySQL with valid host, port, database, username, and password, **When** it starts against a fresh database, **Then** it applies the schema migrations and reads/writes all clinic records in MySQL.
2. **Given** the API is configured for SQLite in local development or tests, **When** the application starts, **Then** existing SQLite workflows continue to work without requiring MySQL.
3. **Given** MySQL is unreachable, credentials are invalid, or a migration fails, **When** the API starts or performs a database operation, **Then** it reports an actionable operational failure and does not silently use SQLite or another database.
4. **Given** the self-hosted Streamlit app can reach the FastAPI service, **When** a doctor or patient signs in, **Then** the Streamlit interface supports the existing role-appropriate attendance, reporting, administration, and feedback workflows through the API.
5. **Given** multiple patients use the Streamlit app concurrently, **When** their requests are made, **Then** each user's API session remains isolated and no user can see another user's data or authentication state.
6. **Given** the patient or doctor signs out or their API session expires, **When** they continue using Streamlit, **Then** the Streamlit-held API session is cleared and the user must authenticate again.
7. **Given** the Streamlit UI is deployed separately from FastAPI, **When** a browser uses the UI, **Then** the UI server calls the configured API server and the browser receives neither MySQL credentials nor FastAPI session secrets.

### Edge Cases

- A patient attempts to check in before the session opens or after the check-in period closes.
- A patient tries to check in more than once, including from separate browser sessions.
- A session is rescheduled or cancelled after some patients have checked in.
- A patient is enrolled after a session has started or removed after it has ended.
- A report has a week with no scheduled sessions or no enrolled patients.
- The weekly report cannot be prepared or the notification email cannot be sent; the doctor must be able to see that delivery failed and access the report when available.
- The clinic crosses a daylight-saving time boundary; session and report dates remain consistent with the clinic's local time.
- A user attempts to access a page, history, or report belonging to a different role or patient.
- A voice recording contains unsupported or mixed languages, background noise, or speech that cannot be recognized confidently.
- Transcription or translation fails after recording, or the patient leaves before reviewing and submitting the draft.
- The LiteLLM gateway is unavailable, rate-limited, or times out; its selected model does not accept audio; or the response omits, mislabels, or malforms either transcript.
- A patient reaches either voice-processing request limit, including while using a different session or device.
- A gateway or application cache attempts to store audio, transcript, translation, credentials, or patient-specific request metadata.
- The gateway or routed model provider has not been approved for processing patient audio, or its data-retention and logging behavior is unknown.
- A patient submits feedback for a session they did not attend or attempts to access another patient's feedback.
- The selected database engine is unsupported or its configuration is incomplete.
- MySQL is unavailable during API startup, a transaction, or schema migration; the API must not switch to a separate SQLite data store.
- The configured MySQL database is not fresh or contains an incompatible schema.
- A Streamlit rerun occurs while a user is signed in, or multiple users share the same Streamlit server process.
- The Streamlit server cannot reach FastAPI, or the configured API base URL points to the wrong service.
- The FastAPI API is restarted while Streamlit users have active sessions.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST require sign-in for patients and the doctor and MUST enforce role-appropriate access to patient, session, and report information.
- **FR-002**: The doctor MUST be able to create, update, and deactivate patient accounts and enroll patients in scheduled sessions.
- **FR-003**: The doctor MUST be able to create, update, reschedule, and cancel sessions, including their date, local start and end times, and enrolled patients.
- **FR-004**: A patient MUST be able to view sessions for which they are enrolled and check in during the session's configured check-in period. The opening and closing instants are inclusive.
- **FR-005**: The system MUST record a patient's check-in against the correct patient and session with a timestamp and MUST prevent more than one check-in record for that patient and session.
- **FR-006**: The system MUST reject check-ins for patients who are not enrolled, sessions that are cancelled, and sessions outside the permitted check-in period, and MUST explain the rejection to the patient.
- **FR-007**: A patient MUST be able to review their own attendance history and MUST NOT be able to view another patient's records.
- **FR-008**: The doctor MUST be able to review session attendance and patient attendance history over a selected date range, including present and absent counts and attendance rate.
- **FR-009**: The system MUST automatically prepare a weekly report listing each patient eligible at session end as present or absent for each scheduled, non-cancelled session in the reporting period. A patient is eligible when enrolled at session end and not removed before that instant.
- **FR-010**: The weekly report MUST use the clinic's local time zone and cover the previous Monday-through-Sunday calendar week. It MUST be available to the doctor by 08:00 the following Monday.
- **FR-011**: The system MUST notify the doctor by email when the weekly report is ready. The email MUST link to the authenticated report and MUST NOT include patient attendance details.
- **FR-012**: The doctor MUST be able to correct an attendance status by recording a reason, and the system MUST retain a traceable record of the correction.
- **FR-013**: The system MUST exclude cancelled sessions entirely from weekly report session and attendance totals, including check-ins recorded before cancellation, and MUST distinguish an empty reporting period from a failed report-generation or delivery operation. Existing attendance records remain in patient history.
- **FR-014**: The system MUST make report preparation or email notification failures visible to the doctor and MUST allow access to a successfully prepared report even if email delivery fails.
- **FR-015**: The system MUST display dates and times consistently in the clinic's configured local time zone.
- **FR-016**: The system MUST collect only information needed to manage patient accounts, session participation, attendance reporting, and session feedback, and MUST restrict personal information to the patient and authorized doctor.
- **FR-017**: A patient MUST be able to record feedback for a session they attended using spoken Urdu, Hindi, or English.
- **FR-018**: The system MUST transcribe English speech into English text and MUST transcribe Urdu or Hindi speech and translate its meaning into English text.
- **FR-019**: Before submission, the system MUST show the patient the recognized source-language text and English result, and allow the patient to correct or discard the draft.
- **FR-020**: The system MUST submit feedback only after the patient confirms it and MUST associate the submitted English text with the correct patient and attended session.
- **FR-021**: The doctor MUST be able to view submitted feedback as English text with its session context, and patients MUST only be able to access their own feedback.
- **FR-022**: The system MUST NOT retain the original audio after transcription and translation are complete, and MUST NOT expose audio recordings to the doctor.
- **FR-023**: If recording, LiteLLM gateway processing, transcription, or translation fails, the system MUST explain the failure and allow the patient to retry or cancel without submitting incomplete or unreviewed feedback.
- **FR-024**: Voice feedback MUST NOT create, modify, or substitute for an attendance record.
- **FR-025**: Before uploading audio to LiteLLM for processing by OpenAI, the system MUST explain that the recording is sent to the gateway and routed to OpenAI, and MUST require the patient's affirmative consent.
- **FR-026**: The patient MAY edit the English result before submission. The temporary source-language transcript MUST NOT be retained after the review flow ends.
- **FR-027**: The system MUST send consented voice audio to LiteLLM from the backend only; it MUST NOT send audio directly from the browser to the gateway or expose gateway credentials to the browser.
- **FR-028**: For each recording, the system MUST make one audio-processing request through LiteLLM's `/v1/responses` endpoint to the configured OpenAI GPT model (default alias `gpt-6.3-astra`). The selected model MUST accept inline audio and return the source-language transcript and English translation in that request; a separate second translation request is out of scope.
- **FR-029**: The LiteLLM response MUST provide a supported source-language code (`ur`, `hi`, or `en`), source-language transcript, and English text. The system MUST validate all required fields before presenting a draft.
- **FR-030**: The LiteLLM gateway address, API credential, and audio-capable model/route MUST be configured server-side, MUST NOT be committed to source control, and MUST NOT appear in application logs or user-visible error messages.
- **FR-031**: Voice processing MUST remain disabled unless the LiteLLM route to OpenAI and its specific GPT model are configured and approved by the clinic for the intended audio, privacy, retention, and regional-processing requirements.
- **FR-032**: Gateway timeouts, rate limits, authentication failures, provider errors, and malformed or unsupported model responses MUST fail closed; the system MUST NOT save feedback or present a fabricated translation.
- **FR-033**: The system MUST limit each authenticated patient to at most 3 gateway-bound voice-processing requests in any rolling 5-minute window and at most 10 in any rolling 24-hour window, across sessions, devices, and API restarts.
- **FR-034**: The system MUST enforce the voice-processing limits after authentication, consent, attendance, and upload validation but before gateway dispatch. A request dispatched to LiteLLM counts even if the gateway or model later fails; a request rejected before dispatch does not count. When a limit is exceeded, the system MUST return a clear retry time (including a `Retry-After` value), MUST NOT dispatch to LiteLLM, and MUST NOT save feedback.
- **FR-035**: The system MUST NOT cache raw audio, source-language transcripts, English translations, or patient-specific voice request/response data in application or gateway response caches.
- **FR-036**: Caching MAY be used only for non-sensitive LiteLLM provider/model metadata, such as capability or health information. Such metadata MUST expire no later than 5 minutes after being cached; cache entries MUST NOT contain API credentials or patient identifiers.
- **FR-037**: To enforce rolling limits across API restarts, the system MUST retain only the patient identifier and gateway-dispatch timestamp for rate-limit accounting, without audio, transcript, or translation content. Rate-limit records MUST be deleted once they are older than 24 hours.
- **FR-038**: The system MUST support SQLite for local development and automated tests and MySQL for deployed operation. The API MUST select its database engine from an explicit `DATABASE_ENGINE` setting; local configuration MAY default to SQLite, while deployment configuration MUST explicitly select MySQL.
- **FR-039**: When `DATABASE_ENGINE=mysql`, the API MUST connect using server-side `SQL_HOST`, `SQL_PORT`, `SQL_DB`, `SQL_USERNAME`, and `SQL_PASSWORD` settings. The default local MySQL host and port are `127.0.0.1` and `3306`; deployed credentials MUST be supplied through the API host's protected environment or secrets store.
- **FR-040**: Both database engines MUST preserve the existing data invariants, authorization, uniqueness, transaction boundaries, timestamp semantics, and report behavior. Schema migrations MUST be supported for both SQLite and MySQL.
- **FR-041**: MySQL connection, authentication, and migration failures MUST be surfaced explicitly. The system MUST NOT silently fall back to SQLite or split reads and writes between database engines.
- **FR-042**: The initial deployed MySQL database MUST be created fresh and then initialized by the application migrations. A one-time migration of existing SQLite database records to MySQL is out of scope for this increment.
- **FR-043**: Database credentials MUST remain on the FastAPI host, MUST NOT be sent to the Streamlit client or browser, and MUST NOT be written to logs or source control. The deployed database account MUST use least-privilege access required by the application.
- **FR-044**: The deployed MVP UI MUST be a self-hosted Streamlit application. The existing FastAPI backend MUST remain a separately hosted service and the existing React UI MUST NOT be required for the Streamlit deployment.
- **FR-045**: The Streamlit server MUST call FastAPI using a configured API base URL; it MUST NOT connect directly to MySQL or bypass FastAPI authorization and validation.
- **FR-046**: The Streamlit application MUST isolate API clients, cookies, and authentication state per signed-in user session. It MUST NOT share a mutable authenticated HTTP session globally across users.
- **FR-047**: Streamlit MUST clear its user-specific API client and session state on logout and when the backend reports an expired or invalid session. Authentication tokens MUST NOT be placed in URLs or exposed to browser JavaScript.
- **FR-048**: The Streamlit app and FastAPI API MUST be deployable as separate services over HTTPS. Streamlit deployment secrets MUST contain only the API base URL and UI-specific settings; MySQL credentials MUST exist only in the FastAPI service configuration.
- **FR-049**: The existing React UI MAY remain available for local development during the MVP transition, but deployed Streamlit workflows MUST independently support the doctor and patient journeys specified in this document.

### Key Entities *(include if feature involves data)*

- **Patient**: A person receiving physiotherapy who has an account and may be enrolled in sessions.
- **Doctor**: The authorized clinic user who manages patients and sessions and reviews attendance reports.
- **Session**: A scheduled physiotherapy meeting with local date and times, a status, and an enrolled patient roster.
- **Enrollment**: The association between a patient and a session that establishes eligibility to check in and whether an absent status should be reported.
- **Attendance Record**: A patient's status for an enrolled session, including check-in time when present and traceable correction details when amended.
- **Weekly Attendance Report**: A summary for a Monday-through-Sunday period containing session-level present and absent statuses and patient attendance totals.
- **Session Feedback**: Patient-confirmed English text linked to the patient and attended session, with source-language information and no retained audio recording.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: At least 95% of test users can complete a session check-in within 60 seconds of signing in, without assistance.
- **SC-002**: For every completed non-cancelled session in a reporting week, the report accounts for 100% of its enrolled patients as present or absent.
- **SC-003**: The doctor can locate the present/absent status for a selected patient and session in under 2 minutes.
- **SC-004**: Weekly reports are available by 08:00 local time on the Monday after the reporting week in at least 99% of scheduled report runs; any failure is visible to the doctor.
- **SC-005**: Duplicate check-in attempts create no additional attendance records, and patients cannot retrieve another patient's attendance history.
- **SC-006**: Patients can review and submit voice feedback in Urdu, Hindi, or English in under 3 minutes, including English text for the doctor.
- **SC-007**: At least 90% of representative Urdu and Hindi feedback test recordings produce an English translation that bilingual reviewers judge to preserve the speaker's intended meaning.
- **SC-008**: For 100% of successful voice-feedback test cases, one recording results in exactly one LiteLLM gateway request whose validated response contains the source-language transcript and English text; failed or invalid responses create no saved feedback.
- **SC-009**: Automated tests verify that a patient cannot exceed 3 gateway-bound requests in a rolling 5-minute window or 10 in a rolling 24-hour window, including across sessions and API restarts, and that rejected requests produce no gateway call.
- **SC-010**: Automated privacy tests verify that application caches contain no audio, source transcript, English translation, patient-specific request/response data, or gateway credentials.
- **SC-011**: The existing attendance, reporting, administration, and feedback API scenarios pass against both SQLite and a fresh isolated MySQL database with equivalent outcomes.
- **SC-012**: When MySQL is unreachable or incorrectly configured, the deployed API reports a clear failure and performs zero reads or writes against SQLite.
- **SC-013**: In a self-hosted Streamlit deployment, a doctor and multiple patients can complete their permitted workflows without cross-user session or data leakage, and logout invalidates the user's Streamlit-held API session.

## Assumptions

- The first release serves one physiotherapy clinic with one doctor account and its registered patients; support for multiple clinics and additional staff roles is out of scope.
- The doctor or clinic creates patient accounts and enrolls patients; open public self-registration is out of scope.
- The doctor configures the clinic's time zone and a check-in opening and closing period for each session. If no clinic-specific period is configured, check-in is open from 30 minutes before session start until the scheduled session end.
- A check-in is accepted exactly at either configured boundary; the system rejects it only before opening or after closing.
- A patient is report-eligible only if enrolled at session end and not removed before that instant. Cancelling a session excludes it from the weekly report entirely, even if a patient checked in before it was cancelled.
- A patient is considered absent when they are enrolled in a scheduled, non-cancelled session and have no valid check-in by the end of the session.
- Weekly reports cover Monday through Sunday in the clinic's local time zone and are generated by 08:00 the next Monday. The doctor is notified by email, while patient-level details remain behind sign-in.
- Attendance summaries show counts and rates; the clinic defines what level constitutes a "regular" attendee. The app does not impose a clinical attendance threshold.
- Voice feedback is a short, optional comment about a session, limited to 2 minutes per recording. It is not a voice-control interface or a channel for urgent medical or emergency communication.
- The patient can review the recognized Urdu or Hindi text and its English translation before submitting. Only the confirmed English text and source-language label are retained; the original recording and temporary source-language transcript are discarded after submission or cancellation.
- Voice audio is processed through LiteLLM in a single Responses API request to an OpenAI GPT model. The default deployment alias is `gpt-6.3-astra`; the alias remains configurable and the clinic must validate Urdu/Hindi quality, response format, provider terms, and data handling before enabling real-patient processing.
- Voice processing is limited to 3 gateway-bound requests per patient per rolling 5 minutes and 10 per rolling 24 hours. Audio and voice results are never cached; only bounded, time-limited, non-sensitive provider/model metadata may be cached.
- OpenAI is the selected downstream model provider. `gpt-6.3-astra` is the configured default model alias, and deployments may override it. Rate-limit records store only patient identifiers and dispatch timestamps for up to 24 hours.
- `DATABASE_ENGINE=sqlite` is used for local development and automated tests; deployed API services use `DATABASE_ENGINE=mysql`.
- The deployed MySQL database starts empty; no existing SQLite patient, session, attendance, or feedback data is imported in this increment.
- MySQL settings use `SQL_HOST=127.0.0.1`, `SQL_PORT=3306`, `SQL_DB`, `SQL_USERNAME`, and `SQL_PASSWORD`; the deployment uses a dedicated least-privilege account and protected secrets.
- The deployed UI is self-hosted Streamlit and calls a separately hosted FastAPI service server-to-server. MySQL credentials are never configured in Streamlit.
- The Streamlit app uses per-user session state for API authentication; it does not share authenticated API clients between users.
- Voice feedback is available only to the patient who attended the linked session and the authorized doctor. It is separate from attendance status and is not included in the weekly attendance email.
- The app stores only the minimum patient identity and contact information needed for account access and attendance operations. Medical notes and treatment records are out of scope.
- The clinic is responsible for configuring appropriate account access, email contact details, data retention, and compliance with applicable privacy requirements.
