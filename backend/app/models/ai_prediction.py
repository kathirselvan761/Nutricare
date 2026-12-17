from sqlalchemy import Column, DateTime, Float, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.database import Base


class AiPrediction(Base):
    __tablename__ = "ai_predictions"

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

    model_name = Column(String(100), nullable=False)
    model_version = Column(String(50), nullable=True)

    input_snapshot = Column(JSONB, nullable=False)
    prediction_result = Column(JSONB, nullable=True)

    prediction_status = Column(String(30), nullable=False)
    execution_time = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=text("NOW()")
    )
