from sqlalchemy import Column, String, DateTime, ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Doctor(Base):
    __tablename__ = "doctors"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False
    )

    qualification = Column(String(150))
    specialization = Column(String(150))
    license_number = Column(String(100), unique=True)

    verification_status = Column(
        String(20),
        server_default=text("'pending'")
    )
    rejection_reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=text("NOW()")
    )