from sqlalchemy import Column, String, Boolean, DateTime, text
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    full_name = Column(String(150), nullable=True)
    email = Column(String(255), unique=True, nullable=True)
    password_hash = Column(String, nullable=True)

    role = Column(String(20), nullable=False)

    phone_number = Column(String(20))
    is_active = Column(Boolean, server_default=text("true"))

    created_at = Column(DateTime(timezone=True), server_default=text("NOW()"))
    updated_at = Column(DateTime(timezone=True), server_default=text("NOW()"))