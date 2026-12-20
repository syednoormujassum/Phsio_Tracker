from fastapi import APIRouter, Depends

from app.api.dependencies import get_db, require_role

router = APIRouter(prefix="/api")


@router.get("/clinic")
def get_clinic(_user: dict = Depends(require_role("doctor")), db=Depends(get_db)):
    clinic = db.execute(
        "SELECT name, time_zone AS timeZone FROM clinic WHERE id = 'default'"
    ).fetchone()
    return dict(clinic) if clinic else {"name": "", "timeZone": ""}
