from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.api.dependencies import get_db, require_role
from app.services.attendance_correction_service import correct_attendance
from app.services.attendance_service import (
    check_in_patient,
    get_patient_attendance_report,
    list_patient_attendance,
    list_patient_sessions,
)

router = APIRouter(prefix="/api")


class CorrectionInput(BaseModel):
    status: str
    reason: str = Field(min_length=1, max_length=500)


@router.get("/patient/sessions")
def patient_sessions(
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_role("patient")),
    db=Depends(get_db),
):
    return {
        "sessions": list_patient_sessions(
            db, patient_id=user["id"], from_date=from_date, to_date=to_date
        )
    }


@router.get("/patient/attendance")
def patient_attendance(
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    user: dict = Depends(require_role("patient")),
    db=Depends(get_db),
):
    return list_patient_attendance(
        db, patient_id=user["id"], from_date=from_date, to_date=to_date
    )


@router.post("/sessions/{sessionId}/check-ins", status_code=201)
def check_in(
    sessionId: str,
    request: Request,
    user: dict = Depends(require_role("patient")),
    db=Depends(get_db),
):
    return check_in_patient(
        db,
        patient_id=user["id"],
        session_id=sessionId,
        now=request.app.state.now(),
    )


@router.get("/patients/{patientId}/attendance")
def patient_attendance_report(
    patientId: str,
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return get_patient_attendance_report(
        db, patientId, from_date=from_date, to_date=to_date
    )


@router.patch("/attendance/{attendanceId}")
def attendance_correction(
    attendanceId: str,
    payload: CorrectionInput,
    user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return correct_attendance(
        db,
        attendance_id=attendanceId,
        doctor_id=user["id"],
        status=payload.status,
        reason=payload.reason,
    )
