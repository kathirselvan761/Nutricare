from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from app.database import Base


class HealthSurvey(Base):
    __tablename__ = "health_surveys"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    age = Column(Integer)
    gender = Column(String(30))

    height_cm = Column(Numeric(5, 2))
    weight_kg = Column(Numeric(5, 2))
    waist_cm = Column(Numeric(5, 2))

    diagnosed_conditions = Column(ARRAY(Text))
    other_conditions = Column(Text)
    disease_duration = Column(String(100))

    medications = Column(ARRAY(Text))
    family_history = Column(Text)

    activity_level = Column(String(50))
    smoking_status = Column(String(30))

    created_at = Column(
        DateTime(timezone=True),
        server_default=text("NOW()")
    )