from uuid import UUID

from pydantic import BaseModel


class AnonymousPatientResponse(BaseModel):
    patient_id: UUID
    access_token: str
    token_type: str = "bearer"


class SessionRevokeResponse(BaseModel):
    message: str
