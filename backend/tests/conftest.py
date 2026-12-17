import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Text, TypeDecorator, create_engine, event
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateColumn

# Ensure backend/ is on sys.path regardless of where pytest is invoked from
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AiPrediction,
    DeviceToken,
    DietSurvey,
    Doctor,
    DoctorDietaryRecommendation,
    DoctorPatientAssignment,
    DoctorRecommendationMeal,
    HealthSurvey,
    Notification,
    NotificationPreference,
    NutritionalAnalysisHistory,
    NutritionalFood,
    NutritionalSuggestion,
    NutritionalSuggestionItem,
    PatientFoodLog,
    PatientPreference,
    PatientQuarterlyHealthSnapshot,
    PatientSession,
    PatientWeeklyCompliance,
    User,
)

# ---------------------------------------------------------------------------
# SQLite compatibility hooks for PostgreSQL-specific column types & defaults.
# These apply ONLY to the "sqlite" dialect used in tests and do not alter
# production PostgreSQL behavior.
# ---------------------------------------------------------------------------


class _SQLiteArray(TypeDecorator):
    """Store PostgreSQL ARRAY columns as JSON-encoded text in SQLite."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            return json.loads(value)
        return value


for _table in Base.metadata.tables.values():
    for _col in _table.columns:
        if isinstance(_col.type, ARRAY):
            _col.type = _SQLiteArray()


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(CreateColumn, "sqlite")
def _compile_create_column_sqlite(element, compiler, **kw):
    """Rewrite PostgreSQL server_default expressions for SQLite DDL."""
    text_sql = compiler.visit_create_column(element, **kw)
    text_sql = text_sql.replace("DEFAULT gen_random_uuid()", "DEFAULT (gen_random_uuid())")
    text_sql = text_sql.replace("DEFAULT NOW()", "DEFAULT CURRENT_TIMESTAMP")
    return text_sql


@event.listens_for(DietSurvey, "before_insert")
def _on_diet_survey_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(User, "before_insert")
def _on_user_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = now
    if target.updated_at is None:
        target.updated_at = now


@event.listens_for(PatientSession, "before_insert")
def _on_patient_session_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(PatientPreference, "before_insert")
def _on_patient_preference_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = now
    if target.updated_at is None:
        target.updated_at = now


@event.listens_for(PatientFoodLog, "before_insert")
def _on_patient_food_log_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(PatientWeeklyCompliance, "before_insert")
def _on_patient_weekly_compliance_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = now
    if target.updated_at is None:
        target.updated_at = now


@event.listens_for(PatientQuarterlyHealthSnapshot, "before_insert")
def _on_patient_quarterly_snapshot_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(Notification, "before_insert")
def _on_notification_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(NotificationPreference, "before_insert")
def _on_notification_pref_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.updated_at is None:
        target.updated_at = datetime.now(timezone.utc)


@event.listens_for(DeviceToken, "before_insert")
def _on_device_token_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if target.id is None:
        target.id = uuid.uuid4()
    if target.last_seen_at is None:
        target.last_seen_at = now
    if target.created_at is None:
        target.created_at = now


@event.listens_for(HealthSurvey, "before_insert")
def _on_health_survey_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(Doctor, "before_insert")
def _on_doctor_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(DoctorPatientAssignment, "before_insert")
def _on_assignment_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.assigned_at is None:
        target.assigned_at = datetime.now(timezone.utc)


@event.listens_for(AiPrediction, "before_insert")
def _on_ai_prediction_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(DoctorDietaryRecommendation, "before_insert")
def _on_doc_rec_before_insert(mapper, connection, target):
    now = datetime.now(timezone.utc)
    if target.id is None:
        target.id = uuid.uuid4()
    if target.status is None:
        target.status = "DRAFT"
    if target.created_at is None:
        target.created_at = now
    if target.updated_at is None:
        target.updated_at = now


@event.listens_for(DoctorRecommendationMeal, "before_insert")
def _on_doc_rec_meal_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.sort_order is None:
        target.sort_order = 0
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(NutritionalFood, "before_insert")
def _on_nutritional_food_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.verification_status is None:
        target.verification_status = "verified"
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(NutritionalAnalysisHistory, "before_insert")
def _on_nutritional_analysis_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(NutritionalSuggestion, "before_insert")
def _on_nutritional_suggestion_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


@event.listens_for(NutritionalSuggestionItem, "before_insert")
def _on_nutritional_suggestion_item_before_insert(mapper, connection, target):
    if target.id is None:
        target.id = uuid.uuid4()
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)
    if target.created_at is None:
        target.created_at = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Isolated per-test SQLite in-memory database fixtures
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="function")
def db_engine():
    """Create a fresh, isolated in-memory SQLite engine for each test."""
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _register_sqlite_functions(dbapi_connection, connection_record):
        dbapi_connection.create_function("gen_random_uuid", 0, lambda: str(uuid.uuid4()))
        dbapi_connection.create_function(
            "NOW", 0, lambda: datetime.now(timezone.utc).isoformat()
        )
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    """Provide an isolated SQLAlchemy Session bound to the test SQLite engine."""
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=db_engine
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Provide a FastAPI TestClient with get_db overridden to use db_session."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def anonymous_session(client):
    """Create an anonymous patient session via the API and return its details."""
    res = client.post("/api/patients/anonymous")
    assert res.status_code == 200
    body = res.json()
    return {
        "patient_id": uuid.UUID(body["patient_id"]),
        "access_token": body["access_token"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


@pytest.fixture(scope="function")
def sample_patient(db_session, anonymous_session):
    """Return the User record for the active anonymous patient session."""
    return (
        db_session.query(User)
        .filter(User.id == anonymous_session["patient_id"])
        .first()
    )


@pytest.fixture(scope="function")
def auth_headers(anonymous_session):
    """Return Bearer Authorization headers for sample_patient."""
    return anonymous_session["headers"]


@pytest.fixture
def valid_survey_payload(sample_patient):
    """Return a valid Dietary Survey creation payload for sample_patient."""
    return {
        "patient_id": str(sample_patient.id),
        "food_preference": "Vegetarian",
        "allergies": ["peanuts", "shellfish"],
        "dietary_restrictions": ["gluten-free"],
        "meals_per_day": 3,
        "water_intake_ml": 2500,
        "breakfast": {"foods": ["oatmeal", "berries"]},
        "lunch": {"foods": ["quinoa salad", "chickpeas"]},
        "dinner": {"foods": ["lentil soup", "steamed vegetables"]},
        "snacks": {"foods": ["almonds", "apple"]},
        "food_consumption": {"vegetables": "daily", "sugar": "low"},
        "additional_notes": "Prefers warm meals in the evening.",
    }
