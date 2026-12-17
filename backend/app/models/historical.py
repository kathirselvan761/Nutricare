from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID

from app.database import Base


class PatientPreference(Base):
    __tablename__ = "patient_preferences"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    fitness_goal = Column(String(100), nullable=True)
    cuisine_preferences = Column(ARRAY(Text), nullable=True)
    dietary_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))


class PatientFoodLog(Base):
    __tablename__ = "patient_food_logs"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    food_name = Column(String(200), nullable=False)
    cuisine_type = Column(String(100), nullable=True)
    meal_category = Column(String(30), nullable=False)
    consumed_at = Column(DateTime(timezone=True), nullable=False)
    quantity_value = Column(Numeric(8, 2), nullable=True)
    quantity_unit = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))


class PatientWeeklyCompliance(Base):
    __tablename__ = "patient_weekly_compliance"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    iso_year = Column(SmallInteger, nullable=False)
    week_of_year = Column(SmallInteger, nullable=False)
    month = Column(SmallInteger, nullable=False)

    health_compliance_rate = Column(Float, nullable=True)
    previous_week_compliance = Column(Float, nullable=True)
    weekly_compliance_change = Column(Float, nullable=True)
    compliance_rolling_3weeks = Column(Float, nullable=True)
    compliance_rolling_4weeks = Column(Float, nullable=True)
    compliance_std_4weeks = Column(Float, nullable=True)
    calculation_version = Column(String(50), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))

    __table_args__ = (
        UniqueConstraint("patient_id", "iso_year", "week_of_year"),
        CheckConstraint("week_of_year BETWEEN 1 AND 53"),
        CheckConstraint("month BETWEEN 1 AND 12"),
    )


class PatientQuarterlyHealthSnapshot(Base):
    __tablename__ = "patient_quarterly_health_snapshots"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_year = Column(SmallInteger, nullable=False)
    quarter = Column(SmallInteger, nullable=False)
    source_health_survey_id = Column(
        UUID(as_uuid=True),
        ForeignKey("health_surveys.id", ondelete="SET NULL"),
        nullable=True,
    )

    current_bmi = Column(Float, nullable=False)
    previous_quarter_bmi = Column(Float, nullable=True)
    bmi_change = Column(Float, nullable=True)
    quarterly_bmi_difference = Column(Float, nullable=True)
    bmi_rolling_2quarters = Column(Float, nullable=True)

    compliance_rate = Column(Float, nullable=True)
    previous_quarter_compliance = Column(Float, nullable=True)
    compliance_improvement = Column(Float, nullable=True)
    quarterly_compliance_difference = Column(Float, nullable=True)
    compliance_rolling_2quarters = Column(Float, nullable=True)

    condition_severity_change = Column(Float, nullable=True)
    nutritional_gap_score = Column(Float, nullable=True)
    health_trend = Column(String(50), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))

    __table_args__ = (
        UniqueConstraint("patient_id", "snapshot_year", "quarter"),
        CheckConstraint("quarter BETWEEN 1 AND 4"),
    )
