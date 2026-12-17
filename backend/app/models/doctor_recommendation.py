from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class DoctorDietaryRecommendation(Base):
    __tablename__ = "doctor_dietary_recommendations"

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

    doctor_id = Column(
        UUID(as_uuid=True),
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
    )

    title = Column(String(200), nullable=False)
    summary = Column(Text, nullable=True)
    dietary_objective = Column(String(300), nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)

    status = Column(
        String(20),
        nullable=False,
        server_default=text("'DRAFT'"),
    )

    doctor_comments = Column(Text, nullable=True)
    source_analysis_id = Column(
        UUID(as_uuid=True),
        ForeignKey("nutritional_analyses.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )
    submitted_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    meals = relationship(
        "DoctorRecommendationMeal",
        back_populates="recommendation",
        cascade="all, delete-orphan",
        order_by="DoctorRecommendationMeal.sort_order.asc(), DoctorRecommendationMeal.created_at.asc()",
    )

    __table_args__ = (
        Index("idx_doc_rec_patient_created", "patient_id", "created_at"),
        Index("idx_doc_rec_doctor_patient", "doctor_id", "patient_id"),
        Index("idx_doc_rec_status", "status"),
    )


class DoctorRecommendationMeal(Base):
    __tablename__ = "doctor_recommendation_meals"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    recommendation_id = Column(
        UUID(as_uuid=True),
        ForeignKey("doctor_dietary_recommendations.id", ondelete="CASCADE"),
        nullable=False,
    )

    meal_type = Column(String(40), nullable=False)
    meal_time = Column(String(40), nullable=True)
    food_name = Column(String(200), nullable=False)
    quantity = Column(Float, nullable=True)
    unit = Column(String(60), nullable=True)
    preparation_notes = Column(Text, nullable=True)
    additional_notes = Column(Text, nullable=True)

    sort_order = Column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    recommendation = relationship(
        "DoctorDietaryRecommendation",
        back_populates="meals",
    )

    __table_args__ = (
        Index("idx_doc_rec_meals_rec_id", "recommendation_id", "sort_order"),
    )
