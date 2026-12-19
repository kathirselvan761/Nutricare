from app.dependencies.auth import (
    generate_access_token,
    get_current_patient,
    get_current_session,
    hash_password,
    hash_token,
    require_admin,
    require_approved_doctor,
    require_patient,
    verify_password,
)
