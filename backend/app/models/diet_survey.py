from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from app.database import Base


class DietSurvey(Base):
    __tablename__ = "diet_surveys"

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

    food_preference = Column(String(50))

    allergies = Column(ARRAY(Text))
    dietary_restrictions = Column(ARRAY(Text))

    meals_per_day = Column(Integer)
    water_intake_ml = Column(Integer)

    breakfast = Column(JSONB)
    lunch = Column(JSONB)
    dinner = Column(JSONB)
    snacks = Column(JSONB)

    food_consumption = Column(JSONB)

    additional_notes = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        server_default=text("NOW()")
    )