import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LOCAL_PART_REGEX = re.compile(r"^[a-z0-9._+-]+$")
_DOMAIN_LABEL_REGEX = re.compile(r"^[a-z0-9-]+$")
_TLD_REGEX = re.compile(r"^[a-z]{2,}$")


def validate_nutricare_email(raw_email: str) -> str:
    cleaned = raw_email.strip() if raw_email is not None else ""
    if not cleaned:
        raise ValueError("Email address is required")
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("Email address must not contain spaces")
    normalized = cleaned.lower()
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
    if len(labels) < 2 or not any("a" <= ch <= "z" for ch in labels[-2]):
        raise ValueError("Email domain format is invalid")
    if not _TLD_REGEX.match(labels[-1]):
        raise ValueError("Email domain extension must contain at least 2 letters")
    return normalized


def validate_nutricare_phone(raw_phone: Optional[str], required: bool = False) -> Optional[str]:
    if raw_phone is None:
        if required:
            raise ValueError("Mobile number is required")
        return None
    cleaned = raw_phone.strip()
    if not cleaned:
        if required:
            raise ValueError("Mobile number is required")
        return None
    if any(ch.isalpha() for ch in cleaned):
        raise ValueError("Mobile number must not contain letters")
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("Mobile number must not contain spaces")
    if cleaned.startswith("+91"):
        digits = cleaned[3:]
        if not digits.isdigit():
            raise ValueError("Mobile number format is invalid")
    elif cleaned.startswith("+"):
        raise ValueError("Only Indian (+91) 10-digit mobile numbers are supported")
    elif not cleaned.isdigit():
        raise ValueError("Mobile number must contain digits only")
    elif len(cleaned) == 12 and cleaned.startswith("91"):
        digits = cleaned[2:]
    else:
        digits = cleaned

    if len(digits) != 10:
        raise ValueError("Mobile number must be a valid 10-digit Indian number (with optional +91)")
    if digits[0] not in "6789":
        raise ValueError("Indian mobile number must start with 6, 7, 8, or 9")
    return f"+91{digits}"


from app.schemas.patient import PatientProfileResponse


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

    @validator("phone_number")
    def _validate_phone(cls, v: Optional[str]) -> Optional[str]:
        return validate_nutricare_phone(v, required=False)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @validator("email")
    def _normalize_email(cls, v: str) -> str:
        return validate_nutricare_email(v)

    @validator("password")
    def _non_empty_password(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Password is required")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_new_password: str = Field(..., min_length=1, max_length=128)

    @validator("current_password")
    def _validate_current_password(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Current password is required")
        return v

    @validator("new_password")
    def _validate_new_password(cls, v: str, values: dict) -> str:
        validated = validate_nutricare_registration_password(v)
        if "current_password" in values and validated == values["current_password"]:
            raise ValueError("New password must be different from current password")
        return validated

    @validator("confirm_new_password")
    def _validate_confirm(cls, v: str, values: dict) -> str:
        if "new_password" in values and v != values["new_password"]:
            raise ValueError("New passwords do not match")
        return v


class AuthResponse(BaseModel):
    patient_id: UUID
    access_token: str
    token_type: str = "bearer"
    profile: PatientProfileResponse
