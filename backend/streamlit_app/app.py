from __future__ import annotations

import os
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import streamlit as st
from dotenv import load_dotenv

from streamlit_app.api_client import APIClient, APIClientError
from streamlit_app.audio import wav_duration_ms

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

st.set_page_config(
    page_title="Physio Attendance",
    page_icon="🩺",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background: #f5f8f8; }
    [data-testid="stHeader"] { background: rgba(245, 248, 248, .9); }
    [data-testid="stSidebar"] { background: #edf4f3; }
    div[data-testid="stMetric"] {
      background: #ffffff;
      border: 1px solid #dce8e6;
      border-radius: 12px;
      padding: 14px 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _api_base_url() -> str:
    return os.getenv("STREAMLIT_API_BASE_URL", "http://localhost:3000/api")


def _clear_session(*, notice: str | None = None) -> None:
    client = st.session_state.pop("api_client", None)
    if client is not None:
        client.close()
    for key in (
        "user",
        "feedback_session_id",
        "feedback_session_title",
        "feedback_draft",
        "feedback_text",
        "feedback_language",
    ):
        st.session_state.pop(key, None)
    if notice:
        st.session_state["notice"] = notice


def _handle_api_error(error: APIClientError) -> None:
    if error.status_code == 401:
        _clear_session(notice="Your sign-in has expired. Please sign in again.")
        st.rerun()
    st.error(error)


def _login() -> None:
    st.title("Physiotherapy attendance")
    st.caption("A private space for patients and the clinic team.")
    with st.form("sign-in"):
        email = st.text_input("Email", autocomplete="email")
        password = st.text_input("Password", type="password", autocomplete="current-password")
        submit = st.form_submit_button("Sign in", type="primary")
    if not submit:
        return
    try:
        client = APIClient(
            _api_base_url(),
            require_https=os.getenv("APP_ENV", "development").lower() == "production",
        )
        user = client.login(email, password)
    except (APIClientError, ValueError) as error:
        if "client" in locals():
            client.close()
        st.error(error)
        return
    st.session_state["api_client"] = client
    st.session_state["user"] = user
    st.session_state.pop("notice", None)
    st.rerun()


def _call_api(operation):
    try:
        return operation()
    except APIClientError as error:
        _handle_api_error(error)
        return None


def _clinic(client: APIClient) -> dict | None:
    result = _call_api(lambda: client.get("clinic"))
    return result if isinstance(result, dict) else None


def _render_patient_attendance(client: APIClient) -> None:
    sessions_response = _call_api(lambda: client.get("patient/sessions"))
    attendance = _call_api(lambda: client.get("patient/attendance"))
    if not isinstance(sessions_response, dict) or not isinstance(attendance, dict):
        return

    sessions_tab, history_tab = st.tabs(["Sessions", "Attendance history"])
    with sessions_tab:
        sessions = sessions_response.get("sessions", [])
        if not sessions:
            st.info("There are no enrolled sessions to show.")
        for session in sessions:
            with st.container(border=True):
                st.subheader(session["title"])
                st.caption(
                    f"{session['startsAt']} · {session['timeZone']} · "
                    f"{session['status'].capitalize()}"
                )
                attendance_status = session.get("attendanceStatus")
                if attendance_status:
                    st.success(f"Attendance recorded: {attendance_status}.")
                elif session["status"] == "scheduled":
                    if st.button("Check in", key=f"checkin-{session['id']}"):
                        result = _call_api(
                            lambda: client.post(f"sessions/{quote(session['id'], safe='')}/check-ins")
                        )
                        if result is not None:
                            st.success("Your attendance has been recorded.")
                            st.rerun()
                if attendance_status == "present":
                    if st.button("Share session feedback", key=f"feedback-{session['id']}"):
                        st.session_state["feedback_session_id"] = session["id"]
                        st.session_state["feedback_session_title"] = session["title"]
                        st.rerun()

    with history_tab:
        totals = attendance["totals"]
        metrics = st.columns(4)
        metrics[0].metric("Sessions", totals["sessions"])
        metrics[1].metric("Present", totals["present"])
        metrics[2].metric("Absent", totals["absent"])
        metrics[3].metric("Attendance rate", f"{totals['rate']}%")
        records = attendance.get("records", [])
        if records:
            st.dataframe(
                [
                    {
                        "Session": row["title"],
                        "Date": row["startsAt"],
                        "Status": row["status"],
                        "Check-in": row["checkInAt"] or "—",
                    }
                    for row in records
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.info("Your attendance history will appear here.")


def _render_patient_feedback(client: APIClient, session_id: str) -> None:
    session_title = st.session_state.get("feedback_session_title", "your session")
    st.subheader(f"Feedback · {session_title}")
    st.info(
        "After you consent, the recording is sent to the clinic's configured processor "
        "to prepare a transcript and English translation. Audio is not saved by the app."
    )
    draft = st.session_state.get("feedback_draft")
    if not draft:
        with st.form("voice-feedback"):
            language = st.selectbox(
                "Language spoken",
                options=("ur", "hi", "en"),
                format_func={"ur": "Urdu", "hi": "Hindi", "en": "English"}.get,
            )
            consent = st.checkbox("I consent to processing this recording.")
            recording = st.audio_input("Record a short comment")
            transcribe = st.form_submit_button("Transcribe and review", type="primary")
        if transcribe:
            if not consent:
                st.error("Please give consent before processing a recording.")
                return
            if recording is None:
                st.error("Record audio before submitting.")
                return
            audio = recording.getvalue()
            try:
                duration_ms = wav_duration_ms(audio)
            except ValueError:
                st.error("The recording could not be read. Please record it again.")
                return
            if duration_ms <= 0 or duration_ms > 120_000:
                st.error("Recordings must be no longer than 2 minutes.")
                return
            result = _call_api(
                lambda: client.post(
                    f"sessions/{quote(session_id, safe='')}/feedback/transcriptions",
                    files={"audio": ("feedback.wav", audio, "audio/wav")},
                    data={
                        "consentForProcessing": "true",
                        "recordingDurationMs": str(duration_ms),
                        "languageHint": language,
                    },
                )
            )
            if isinstance(result, dict):
                st.session_state["feedback_draft"] = result
                st.session_state["feedback_language"] = result["sourceLanguage"]
                st.rerun()
        return

    st.text_area("Recognized speech", value=draft["sourceText"], disabled=True, height=120)
    with st.form("confirm-feedback"):
        language = st.selectbox(
            "Source language",
            options=("ur", "hi", "en"),
            index=("ur", "hi", "en").index(st.session_state.get("feedback_language", draft["sourceLanguage"])),
        )
        english_text = st.text_area(
            "English text to share with your doctor",
            value=draft["englishText"],
            max_chars=5000,
            height=160,
            key="feedback_text",
        )
        confirm, discard = st.columns(2)
        submit = confirm.form_submit_button("Confirm and submit", type="primary")
        cancel = discard.form_submit_button("Discard draft")
    if cancel:
        st.session_state.pop("feedback_draft", None)
        st.session_state.pop("feedback_text", None)
        st.rerun()
    if submit:
        result = _call_api(
            lambda: client.post(
                f"sessions/{quote(session_id, safe='')}/feedback",
                json={"sourceLanguage": language, "englishText": english_text},
            )
        )
        if isinstance(result, dict):
            st.session_state.pop("feedback_draft", None)
            st.session_state.pop("feedback_text", None)
            st.session_state.pop("feedback_session_id", None)
            st.success("Your confirmed feedback was shared with the doctor.")
            st.rerun()


def _previous_week(time_zone: str) -> date:
    today = datetime.now(ZoneInfo(time_zone)).date()
    return today - timedelta(days=today.weekday() + 7)


def _render_doctor_report(client: APIClient, clinic: dict) -> None:
    time_zone = clinic.get("timeZone", "UTC")
    st.title("Weekly attendance")
    st.caption(f"Clinic time zone: {time_zone}")
    default_week = _previous_week(time_zone)
    query_week = st.query_params.get("reportWeek")
    try:
        linked_week = date.fromisoformat(query_week) if query_week else None
    except ValueError:
        linked_week = None
    if linked_week is None or linked_week.weekday() != 0:
        linked_week = default_week
    week_start = st.date_input("Week starting Monday", value=linked_week)
    if week_start.weekday() != 0:
        st.warning("Choose a Monday to view a weekly report.")
        return
    report = None
    try:
        report = client.get(f"reports/weekly/{week_start.isoformat()}")
    except APIClientError as error:
        if error.status_code == 401:
            _handle_api_error(error)
        elif error.code == "REPORT_NOT_FOUND":
            st.info("The weekly report has not been prepared yet.")
        else:
            st.error(error)
    if report:
        totals = report["totals"]
        metrics = st.columns(4)
        metrics[0].metric("Sessions", totals["sessions"])
        metrics[1].metric("Present", totals["present"])
        metrics[2].metric("Absent", totals["absent"])
        metrics[3].metric("Attendance rate", f"{totals['rate']}%")
        if report["emailStatus"] == "failed":
            st.warning("The report is ready, but its notification email was not delivered.")
        st.subheader(f"{report['weekStart']} to {report['weekEnd']}")
        corrections = []
        for session in report["sessions"]:
            with st.expander(f"{session['title']} · {session['startsAt']}", expanded=True):
                people = session["patients"]
                st.dataframe(
                    [
                        {
                            "Patient": row["displayName"],
                            "Attendance": row["status"],
                            "Check-in": row["checkInAt"] or "—",
                        }
                        for row in people
                    ],
                    width="stretch",
                    hide_index=True,
                )
                corrections.extend(
                    [
                        (row["attendanceId"], row["displayName"], row["status"])
                        for row in people
                        if row["attendanceId"]
                    ]
                )
        if corrections:
            st.subheader("Correct attendance")
            labels = {
                f"{name} · {attendance_id} · currently {status}": (attendance_id, status)
                for attendance_id, name, status in corrections
            }
            with st.form("attendance-correction"):
                selected = st.selectbox("Attendance record", list(labels))
                new_status = st.selectbox("Correct to", ("present", "absent"))
                reason = st.text_input("Reason for correction", max_chars=500)
                submit = st.form_submit_button("Save correction")
            if submit:
                attendance_id, current_status = labels[selected]
                if new_status == current_status:
                    st.error("Choose a status different from the current status.")
                elif not reason.strip():
                    st.error("Enter a reason for the correction.")
                else:
                    updated = _call_api(
                        lambda: client.patch(
                            f"attendance/{quote(attendance_id, safe='')}",
                            json={"status": new_status, "reason": reason},
                        )
                    )
                    if updated is not None:
                        st.success("Attendance correction saved.")
                        st.rerun()

    st.divider()
    st.subheader("Patient attendance trends")
    patients_response = _call_api(lambda: client.get("patients"))
    if not isinstance(patients_response, dict) or not patients_response.get("patients"):
        st.info("Create a patient account to review attendance trends.")
        return
    patients = patients_response["patients"]
    with st.form("patient-trend"):
        selected_patient = st.selectbox(
            "Patient",
            patients,
            format_func=lambda patient: patient["displayName"],
        )
        date_columns = st.columns(2)
        from_date = date_columns[0].date_input("From", value=week_start)
        to_date = date_columns[1].date_input("To", value=week_start + timedelta(days=6))
        view_trend = st.form_submit_button("View range")
    if view_trend:
        result = _call_api(
            lambda: client.get(
                f"patients/{quote(selected_patient['id'], safe='')}/attendance",
                params={"from": from_date.isoformat(), "to": to_date.isoformat()},
            )
        )
        if isinstance(result, dict):
            totals = result["totals"]
            st.write(
                f"{result['patient']['displayName']}: {totals['present']} present, "
                f"{totals['absent']} absent, {totals['rate']}% attendance."
            )


def _render_doctor_patients(client: APIClient) -> None:
    st.title("Patient accounts")
    with st.form("create-patient"):
        display_name = st.text_input("Patient name")
        email = st.text_input("Email")
        password = st.text_input("Temporary password", type="password")
        create = st.form_submit_button("Create patient", type="primary")
    if create:
        result = _call_api(
            lambda: client.post(
                "patients",
                json={
                    "displayName": display_name,
                    "email": email,
                    "temporaryPassword": password,
                },
            )
        )
        if result is not None:
            st.success("Patient account created.")
            st.rerun()
    result = _call_api(lambda: client.get("patients"))
    if not isinstance(result, dict):
        return
    patients = result.get("patients", [])
    st.dataframe(
        [
            {
                "Name": patient["displayName"],
                "Email": patient["email"],
                "Active": patient["active"],
                "Created": patient["createdAt"],
            }
            for patient in patients
        ],
        width="stretch",
        hide_index=True,
    )
    if patients:
        selected = st.selectbox(
            "Update account",
            patients,
            format_func=lambda patient: f"{patient['displayName']} ({'active' if patient['active'] else 'inactive'})",
        )
        with st.form("update-patient"):
            updated_name = st.text_input("Display name", value=selected["displayName"])
            active = st.checkbox("Account active", value=selected["active"])
            save = st.form_submit_button("Save account")
        if save:
            updated = _call_api(
                lambda: client.patch(
                    f"patients/{quote(selected['id'], safe='')}",
                    json={"displayName": updated_name, "active": active},
                )
            )
            if updated is not None:
                st.success("Patient account updated.")
                st.rerun()


def _aware_clinic_time(local_date: date, local_time: time, time_zone: str) -> str:
    return datetime.combine(local_date, local_time, tzinfo=ZoneInfo(time_zone)).astimezone(UTC).isoformat()


def _render_doctor_sessions(client: APIClient, clinic: dict) -> None:
    st.title("Session schedule")
    time_zone = clinic.get("timeZone", "UTC")
    patients_result = _call_api(lambda: client.get("patients"))
    if not isinstance(patients_result, dict):
        return
    patients = patients_result.get("patients", [])
    active_patients = [patient for patient in patients if patient["active"]]
    with st.form("create-session"):
        title = st.text_input("Session title", value="Physiotherapy")
        col1, col2 = st.columns(2)
        starts_date = col1.date_input("Session date", value=date.today())
        starts_time = col1.time_input("Starts at", value=time(9, 0))
        ends_date = col2.date_input("End date", value=starts_date)
        ends_time = col2.time_input("Ends at", value=time(10, 0))
        roster = st.multiselect(
            "Enrolled patients",
            active_patients,
            format_func=lambda patient: patient["displayName"],
        )
        create = st.form_submit_button("Schedule session", type="primary")
    if create:
        try:
            result = _call_api(
                lambda: client.post(
                    "sessions",
                    json={
                        "title": title,
                        "startsAt": _aware_clinic_time(starts_date, starts_time, time_zone),
                        "endsAt": _aware_clinic_time(ends_date, ends_time, time_zone),
                        "patientIds": [patient["id"] for patient in roster],
                    },
                )
            )
        except (OverflowError, ValueError) as error:
            st.error(error)
        else:
            if result is not None:
                st.success("Session scheduled.")
                st.rerun()

    sessions_result = _call_api(lambda: client.get("sessions"))
    if not isinstance(sessions_result, dict):
        return
    st.subheader("Scheduled sessions")
    for session in sessions_result.get("sessions", []):
        with st.expander(f"{session['title']} · {session['startsAt']} · {session['status']}"):
            st.write(f"Enrolled patients: {session['enrolledCount']}")
            current_ids = [patient["id"] for patient in session["patients"]]
            with st.form(f"roster-{session['id']}"):
                next_ids = st.multiselect(
                    "Roster",
                    active_patients,
                    default=[patient for patient in active_patients if patient["id"] in current_ids],
                    format_func=lambda patient: patient["displayName"],
                    key=f"roster-select-{session['id']}",
                )
                save_roster = st.form_submit_button("Save roster")
            if save_roster:
                result = _call_api(
                    lambda: client.patch(
                        f"sessions/{quote(session['id'], safe='')}",
                        json={"patientIds": [patient["id"] for patient in next_ids]},
                    )
                )
                if result is not None:
                    st.success("Session roster updated.")
                    st.rerun()
            if session["status"] == "scheduled":
                with st.form(f"cancel-{session['id']}"):
                    cancel = st.form_submit_button("Cancel session")
                if cancel:
                    result = _call_api(
                        lambda: client.patch(
                            f"sessions/{quote(session['id'], safe='')}",
                            json={"status": "cancelled"},
                        )
                    )
                    if result is not None:
                        st.success("Session cancelled.")
                        st.rerun()


def _render_doctor_feedback(client: APIClient) -> None:
    st.title("Session feedback")
    sessions_result = _call_api(lambda: client.get("sessions"))
    patients_result = _call_api(lambda: client.get("patients"))
    if not isinstance(sessions_result, dict) or not isinstance(patients_result, dict):
        return
    sessions = sessions_result.get("sessions", [])
    if not sessions:
        st.info("No sessions are available.")
        return
    selected = st.selectbox(
        "Session",
        sessions,
        format_func=lambda session: f"{session['title']} · {session['startsAt']}",
    )
    feedback_result = _call_api(
        lambda: client.get(f"sessions/{quote(selected['id'], safe='')}/feedback")
    )
    if not isinstance(feedback_result, dict):
        return
    patient_names = {
        patient["id"]: patient["displayName"] for patient in patients_result.get("patients", [])
    }
    feedback = feedback_result.get("feedback", [])
    if not feedback:
        st.info("There is no confirmed feedback for this session.")
    for item in feedback:
        with st.container(border=True):
            st.caption(
                f"{patient_names.get(item['patientId'], 'Patient')} · "
                f"{item['createdAt']} · {item['sourceLanguage'].upper()}"
            )
            st.write(item["englishText"])
    metadata = _call_api(lambda: client.get("speech/provider-metadata"))
    if isinstance(metadata, dict) and metadata.get("enabled"):
        st.caption(f"Voice processor route: {metadata.get('provider')} · {metadata.get('model')}")


def _render_doctor(client: APIClient, section: str) -> None:
    clinic = _clinic(client)
    if clinic is None:
        return
    if section == "Weekly report":
        _render_doctor_report(client, clinic)
    elif section == "Patients":
        _render_doctor_patients(client)
    elif section == "Sessions":
        _render_doctor_sessions(client, clinic)
    else:
        _render_doctor_feedback(client)


def main() -> None:
    st.title("Physiotherapy attendance")
    notice = st.session_state.pop("notice", None)
    if notice:
        st.info(notice)
    user = st.session_state.get("user")
    if not user:
        _login()
        return
    client: APIClient = st.session_state["api_client"]
    st.sidebar.title("Clinic")
    st.sidebar.caption(f"Signed in as {user['displayName']} · {user['role']}")
    if st.sidebar.button("Sign out"):
        try:
            client.logout()
        except APIClientError as error:
            st.sidebar.error(error)
        finally:
            _clear_session()
        st.rerun()
    if user["role"] == "patient":
        feedback_session_id = st.session_state.get("feedback_session_id")
        if feedback_session_id:
            if st.button("← Back to sessions"):
                st.session_state.pop("feedback_session_id", None)
                st.session_state.pop("feedback_draft", None)
                st.session_state.pop("feedback_text", None)
                st.rerun()
            _render_patient_feedback(client, feedback_session_id)
        else:
            st.title("Your sessions and attendance")
            _render_patient_attendance(client)
    else:
        section = st.sidebar.radio(
            "Clinic tools",
            ("Weekly report", "Patients", "Sessions", "Session feedback"),
        )
        _render_doctor(client, section)


main()
