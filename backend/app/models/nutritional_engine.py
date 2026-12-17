from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


class NutritionalFood(Base):
    __tablename__ = "nutritional_foods"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    food_code = Column(String(60), unique=True, nullable=False)
    food_name = Column(String(200), nullable=False)
    food_category = Column(String(60), nullable=False)
    meal_categories = Column(ARRAY(Text), nullable=False)
    cuisine = Column(String(80), nullable=False)
    serving_size = Column(String(100), nullable=False)

    calories = Column(Float, nullable=False)
    protein_g = Column(Float, nullable=False)
    carbs_g = Column(Float, nullable=False)
    fat_g = Column(Float, nullable=False)
    fibre_g = Column(Float, nullable=False)
    sugar_g = Column(Float, nullable=True)
    sodium_mg = Column(Float, nullable=True)

    micronutrients = Column(JSONB, nullable=True)
    ingredients = Column(ARRAY(Text), nullable=False)
    allergens = Column(ARRAY(Text), nullable=False)
    dietary_category = Column(String(40), nullable=False)
    restrictions_supported = Column(ARRAY(Text), nullable=False)

    data_source = Column(String(150), nullable=False)
    source_reference = Column(String(250), nullable=False)
    verification_status = Column(
        String(40),
        nullable=False,
        server_default=text("'verified'"),
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    __table_args__ = (
        Index("idx_nutritional_foods_diet_cat", "dietary_category"),
        Index("idx_nutritional_foods_cuisine", "cuisine"),
    )


class NutritionalAnalysisHistory(Base):
    __tablename__ = "nutritional_analyses"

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
    requested_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    engine_version = Column(String(40), nullable=False)
    data_completeness = Column(String(30), nullable=False)
    missing_fields = Column(ARRAY(Text), nullable=False)
    bmi = Column(Float, nullable=True)
    excluded_categories = Column(ARRAY(Text), nullable=False)
    summary = Column(JSONB, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    suggestions = relationship(
        "NutritionalSuggestion",
        back_populates="analysis",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_nutritional_analyses_patient_created", "patient_id", "created_at"),
    )


class NutritionalSuggestion(Base):
    __tablename__ = "nutritional_suggestions"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    analysis_id = Column(
        UUID(as_uuid=True),
        ForeignKey("nutritional_analyses.id", ondelete="CASCADE"),
        nullable=False,
    )
    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    engine_version = Column(String(40), nullable=False)
    overall_review_status = Column(String(50), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    analysis = relationship("NutritionalAnalysisHistory", back_populates="suggestions")
    items = relationship(
        "NutritionalSuggestionItem",
        back_populates="suggestion",
        cascade="all, delete-orphan",
        order_by="NutritionalSuggestionItem.score.desc()",
    )

    __table_args__ = (
        Index("idx_nutritional_suggestions_patient_created", "patient_id", "created_at"),
    )


class NutritionalSuggestionItem(Base):
    __tablename__ = "nutritional_suggestion_items"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    suggestion_id = Column(
        UUID(as_uuid=True),
        ForeignKey("nutritional_suggestions.id", ondelete="CASCADE"),
        nullable=False,
    )
    food_id = Column(
        UUID(as_uuid=True),
        ForeignKey("nutritional_foods.id", ondelete="CASCADE"),
        nullable=False,
    )
    meal_category = Column(String(40), nullable=False)
    score = Column(Float, nullable=False)
    review_status = Column(String(50), nullable=False)
    explanation = Column(Text, nullable=False)
    limitations = Column(Text, nullable=True)
    data_source = Column(String(150), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )

    suggestion = relationship("NutritionalSuggestion", back_populates="items")
    food = relationship("NutritionalFood")

    __table_args__ = (
        Index("idx_nutritional_suggestion_items_sug_meal", "suggestion_id", "meal_category"),
    )
