from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.api.dependencies import get_db, require_role
from app.services.patient_service import create_patient, list_patients, update_patient

router = APIRouter(prefix="/api")


class PatientInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    display_name: str = Field(alias="displayName", min_length=1, max_length=160)
    email: EmailStr
    temporary_password: str = Field(alias="temporaryPassword", min_length=12)


class PatientUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    display_name: str | None = Field(default=None, alias="displayName", min_length=1, max_length=160)
    active: bool | None = None


@router.get("/patients")
def get_patients(_user: dict = Depends(require_role("doctor")), db=Depends(get_db)):
    return {"patients": list_patients(db)}


@router.post("/patients", status_code=201)
def post_patient(
    payload: PatientInput,
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return create_patient(
        db,
        {
            "displayName": payload.display_name,
            "email": str(payload.email),
            "temporaryPassword": payload.temporary_password,
        },
    )


@router.patch("/patients/{patientId}")
def patch_patient(
    patientId: str,
    payload: PatientUpdate,
    _user: dict = Depends(require_role("doctor")),
    db=Depends(get_db),
):
    return update_patient(db, patientId, payload.model_dump(exclude_unset=True, by_alias=True))
