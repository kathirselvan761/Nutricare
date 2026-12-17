import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

from app.schemas.patient import PatientProfileResponse

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOCAL_PART_REGEX = re.compile(r"^[a-z0-9._+-]+$")
_DOMAIN_LABEL_REGEX = re.compile(r"^[a-z0-9-]+$")
_TLD_REGEX = re.compile(r"^[a-z]{2,}$")


def validate_nutricare_email(raw_email: str) -> str:
    if not raw_email or not raw_email.strip():
        raise ValueError("Email address is required")
    if any(ch.isspace() for ch in raw_email):
        raise ValueError("Email address must not contain spaces")
    normalized = raw_email.lower()
    if normalized.count("@") != 1:
        raise ValueError("Email address must contain exactly one @ symbol")
    local_part, domain_part = normalized.split("@", 1)
    if not local_part:
        raise ValueError("Email username before @ cannot be empty")
    if local_part.startswith(".") or local_part.endswith("."):
        raise ValueError("Email username cannot start or end with a dot")
    if ".." in local_part or ".." in domain_part:
        raise ValueError("Email address cannot contain consecutive dots")
    if not any("a" <= ch <= "z" for ch in local_part):
        raise ValueError("Email username must contain at least one letter")
    if not _LOCAL_PART_REGEX.match(local_part):
        raise ValueError("Email username contains invalid characters")
    if not domain_part or "." not in domain_part:
        raise ValueError("Email domain must include a valid extension")
    if domain_part.startswith(".") or domain_part.endswith("."):
        raise ValueError("Email domain cannot start or end with a dot")
    labels = domain_part.split(".")
    if any(
        not lbl
        or not _DOMAIN_LABEL_REGEX.match(lbl)
        or lbl.startswith("-")
        or lbl.endswith("-")
        for lbl in labels
    ):
        raise ValueError("Email domain format is invalid")
    if not _TLD_REGEX.match(labels[-1]):
        raise ValueError("Email domain extension must contain at least 2 letters")
    return normalized


def validate_nutricare_name(raw_name: str) -> str:
    cleaned = " ".join(raw_name.strip().split())
    if not cleaned:
        raise ValueError("Full name is required")
    if any(ch.isdigit() for ch in cleaned):
        raise ValueError("Full name must not contain numbers")
    if any(not (ch.isalpha() or ch == " ") for ch in cleaned):
        raise ValueError("Full name must contain only letters and spaces")
    if len(cleaned) < 3:
        raise ValueError("Full name must be at least 3 characters")
    if len(cleaned) > 50:
        raise ValueError("Full name must be at most 50 characters")
    return cleaned


def validate_nutricare_registration_password(password: str) -> str:
    if not password:
        raise ValueError("Password is required")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")
    if len(password) > 12:
        raise ValueError("Password must be at most 12 characters")
    if any(ch.isspace() for ch in password):
        raise ValueError("Password must not contain spaces or whitespace")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one number")
    if not any(not ch.isalnum() and not ch.isspace() for ch in password):
        raise ValueError("Password must include at least one special character")
    return password


class AuthRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=150)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    phone_number: Optional[str] = Field(default=None, max_length=20)

    @validator("full_name")
    def _strip_full_name(cls, v: str) -> str:
        return validate_nutricare_name(v)

    @validator("email")
    def _validate_and_normalize_email(cls, v: str) -> str:
        return validate_nutricare_email(v)

    @validator("password")
    def _validate_registration_password(cls, v: str) -> str:
        return validate_nutricare_registration_password(v)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @validator("email")
    def _normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Invalid email address")
        return cleaned


class AuthResponse(BaseModel):
    patient_id: UUID
    access_token: str
    token_type: str = "bearer"
    profile: PatientProfileResponse
