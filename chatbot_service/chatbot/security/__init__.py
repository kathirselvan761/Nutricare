"""
NutriCare AI - STEP 22 Security, Authentication, Rate Limiting & Log Sanitization.
"""

from chatbot.security.auth import (
    AuthConfigurationError,
    AuthenticatedPrincipal,
    BearerTokenVerifier,
    SecurityAuthConfig,
    get_current_principal,
    get_security_auth_config,
    hash_session_token,
    mint_signed_user_token,
    require_service_or_admin,
)
from chatbot.security.rate_limiter import SlidingWindowRateLimiter
from chatbot.security.sanitizer import mask_secret, sanitize_log_text

__all__ = [
    "AuthConfigurationError",
    "AuthenticatedPrincipal",
    "BearerTokenVerifier",
    "SecurityAuthConfig",
    "SlidingWindowRateLimiter",
    "get_current_principal",
    "get_security_auth_config",
    "hash_session_token",
    "mask_secret",
    "mint_signed_user_token",
    "require_service_or_admin",
    "sanitize_log_text",
]
