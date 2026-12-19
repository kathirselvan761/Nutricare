"""
NutriCare AI - STEP 22 Authentication & RBAC Gateway.

Mirrors the main NutriCare backend security model (`Bearer` SHA-256 session tokens
or HMAC-signed user tokens + trusted service-key headers) without modifying main Nutricare.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass, field
from typing import Literal

from fastapi import Depends, Header, HTTPException

from chatbot.rag.source_schemas import RegistryBaseSchema


UserRole = Literal["patient", "research_developer", "backend_service", "clinician_reviewer"]


class AuthConfigurationError(RuntimeError):
    """Raised when security auth configuration is invalid."""


class AuthenticatedPrincipal(RegistryBaseSchema):
    """Verified caller identity isolated from raw client-supplied user IDs."""

    user_id: str
    role: UserRole
    auth_scheme: Literal["signed_bearer", "session_hash", "service_key"]


def hash_session_token(raw_token: str) -> str:
    """Hash raw Bearer token using SHA-256 matching main NutriCare PatientSession.token_hash."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def mint_signed_user_token(
    *,
    user_id: str,
    role: UserRole = "patient",
    signing_secret: str,
    ttl_seconds: int = 3600,
) -> str:
    """Issue a compact HMAC-SHA256 Bearer token for integration & Android client testing."""
    if not signing_secret or len(signing_secret) < 16:
        raise AuthConfigurationError("Signing secret must be >= 16 characters.")
    payload = json.dumps(
        {"sub": user_id, "role": role, "exp": int(time.time()) + ttl_seconds},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    import base64

    b64_payload = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(signing_secret.encode("utf-8"), b64_payload.encode("ascii"), hashlib.sha256).hexdigest()
    return f"nc1.{b64_payload}.{sig}"


@dataclass(frozen=True, slots=True)
class SecurityAuthConfig:
    """Fail-closed auth configuration loaded safely from environment variables."""

    signing_secret: str = field(default="", repr=False)
    service_api_key: str = field(default="", repr=False)
    require_user_auth: bool = True

    @classmethod
    def from_environment(cls) -> SecurityAuthConfig:
        raw_req = os.getenv("CHATBOT_USER_AUTH_REQUIRED", "true").strip().lower()
        return cls(
            signing_secret=os.getenv("CHATBOT_JWT_SECRET", ""),
            service_api_key=os.getenv("NUTRICARE_BACKEND_SERVICE_KEY", ""),
            require_user_auth=(raw_req != "false"),
        )


class BearerTokenVerifier:
    """Verifies Bearer HMAC-SHA256 tokens, optional registered session hashes, or service keys."""

    def __init__(self, config: SecurityAuthConfig, session_token_lookup: dict[str, str] | None = None) -> None:
        self.config = config
        self._session_hashes = session_token_lookup if session_token_lookup is not None else {}

    def verify_signed_token(self, raw_token: str) -> AuthenticatedPrincipal | None:
        if not self.config.signing_secret or not raw_token.startswith("nc1."):
            return None
        parts = raw_token.split(".")
        if len(parts) != 3:
            return None
        _, b64_payload, sig_hex = parts
        expected_sig = hmac.new(
            self.config.signing_secret.encode("utf-8"),
            b64_payload.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not secrets.compare_digest(sig_hex, expected_sig):
            return None
        import base64

        pad = "=" * ((4 - len(b64_payload) % 4) % 4)
        try:
            data = json.loads(base64.urlsafe_b64decode(b64_payload + pad).decode("utf-8"))
        except Exception:
            return None
        exp = data.get("exp")
        sub = data.get("sub")
        role = data.get("role", "patient")
        if not isinstance(sub, str) or not sub.strip():
            return None
        if isinstance(exp, int) and exp < int(time.time()):
            return None
        if role not in ("patient", "research_developer", "backend_service", "clinician_reviewer"):
            return None
        return AuthenticatedPrincipal(user_id=sub.strip(), role=role, auth_scheme="signed_bearer")

    def verify(
        self,
        *,
        authorization: str | None = None,
        service_key: str | None = None,
        delegated_user_id: str | None = None,
    ) -> AuthenticatedPrincipal:
        if service_key and self.config.service_api_key:
            if secrets.compare_digest(service_key, self.config.service_api_key):
                uid = (delegated_user_id or "nutricare-backend").strip()
                if not uid or len(uid) > 128:
                    raise HTTPException(status_code=400, detail="Invalid delegated user identifier.")
                return AuthenticatedPrincipal(user_id=uid, role="backend_service", auth_scheme="service_key")
            raise HTTPException(status_code=401, detail="Invalid service credentials.")

        if authorization:
            scheme, _, tok = authorization.partition(" ")
            if scheme.lower() == "bearer" and tok.strip():
                raw_tok = tok.strip()
                signed = self.verify_signed_token(raw_tok)
                if signed is not None:
                    return signed
                tok_hash = hash_session_token(raw_tok)
                if tok_hash in self._session_hashes:
                    return AuthenticatedPrincipal(
                        user_id=self._session_hashes[tok_hash],
                        role="patient",
                        auth_scheme="session_hash",
                    )

        raise HTTPException(status_code=401, detail="Authentication credentials missing or invalid.")


def get_security_auth_config() -> SecurityAuthConfig:
    return SecurityAuthConfig.from_environment()


def get_current_principal(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_service_key: str | None = Header(default=None, alias="X-Service-Key"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    cfg: SecurityAuthConfig = Depends(get_security_auth_config),
) -> AuthenticatedPrincipal:
    verifier = BearerTokenVerifier(cfg)
    return verifier.verify(
        authorization=authorization,
        service_key=x_service_key,
        delegated_user_id=x_user_id,
    )


def require_service_or_admin(
    x_service_key: str | None = Header(default=None, alias="X-Service-Key"),
    x_research_token: str | None = Header(default=None, alias="X-Research-Token"),
    cfg: SecurityAuthConfig = Depends(get_security_auth_config),
) -> str:
    """Protect sensitive telemetry/admin routes using configured service or research key."""
    if x_service_key and cfg.service_api_key and secrets.compare_digest(x_service_key, cfg.service_api_key):
        return "backend_service"
    from chatbot.ml_research_config import ResearchAccessConfig
    from chatbot.ml_research_security import ResearchAccessControl

    rcfg = ResearchAccessConfig.from_environment()
    if rcfg.enabled and x_research_token:
        ResearchAccessControl(rcfg).authorize(x_research_token)
        return "research_developer"
    raise HTTPException(status_code=403, detail="Protected endpoint access denied.")
