from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.api.dependencies import get_db, require_role
from app.services.session_service import create_session, list_sessions, update_session

router = APIRouter(prefix="/api")


class SessionInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    title: str = Field(min_length=1, max_length=160)
    starts_at: AwareDatetime = Field(alias="startsAt")
    ends_at: AwareDatetime = Field(alias="endsAt")
    check_in_opens_at: AwareDatetime | None = Field(default=None, alias="checkInOpensAt")
    check_in_closes_at: AwareDatetime | None = Field(default=None, alias="checkInClosesAt")
    patient_ids: list[str] = Field(alias="patientIds")


class SessionUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    title: str | None = Field(default=None, min_length=1, max_length=160)
    starts_at: AwareDatetime | None = Field(default=None, alias="startsAt")
    ends_at: AwareDatetime | None = Field(default=None, alias="endsAt")
    check_in_opens_at: AwareDatetime | None = Field(default=None, alias="checkInOpensAt")
    check_in_closes_at: AwareDatetime | None = Field(default=None, alias="checkInClosesAt")
    patient_ids: list[str] | None = Field(default=None, alias="patientIds")
    status: str | None = None


def _session_input(payload: BaseModel, *, exclude_unset: bool = False) -> dict:
    data = payload.model_dump(by_alias=True, exclude_unset=exclude_unset, mode="json")
    for key in ("startsAt", "endsAt", "checkInOpensAt", "checkInClosesAt"):
        if data.get(key) is not None:
            data[key] = datetime.fromisoformat(data[key].replace("Z", "+00:00"))
    return data


@router.get("/sessions")
def get_sessions(
    from_date: str | None = Query(default=None, alias="from"),
    to_date: str | None = Query(default=None, alias="to"),
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return {"sessions": list_sessions(db, from_date, to_date)}


@router.post("/sessions", status_code=201)
def post_session(
    payload: SessionInput,
    request: Request,
    user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    input_data = _session_input(payload)
    return create_session(db, user["id"], input_data, request.app.state.now())


@router.patch("/sessions/{sessionId}")
def patch_session(
    sessionId: str,
    payload: SessionUpdate,
    request: Request,
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    input_data = _session_input(payload, exclude_unset=True)
    return update_session(db, sessionId, input_data, request.app.state.now())
