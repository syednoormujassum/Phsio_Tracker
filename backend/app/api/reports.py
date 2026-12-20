from fastapi import APIRouter, Depends

from app.api.dependencies import get_db, require_role
from app.core.errors import AppError
from app.services.report_service import get_weekly_report
from app.services.session_service import list_sessions

router = APIRouter(prefix="/api")


@router.get("/reports/weekly/{weekStart}")
def weekly_report(
    weekStart: str,
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return get_weekly_report(db, weekStart)


@router.get("/reports/sessions")
def report_sessions(_user: dict = Depends(require_role("doctor")), db=Depends(get_db)):
    return {"sessions": list_sessions(db)}
