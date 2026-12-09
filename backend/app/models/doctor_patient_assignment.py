from sqlalchemy import Column, String, DateTime, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class DoctorPatientAssignment(Base):
    __tablename__ = "doctor_patient_assignments"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()")
    )

    doctor_id = Column(
        UUID(as_uuid=True),
        ForeignKey("doctors.id"),
        nullable=False
    )

    patient_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    assigned_at = Column(
        DateTime(timezone=True),
        server_default=text("NOW()")
    )

    status = Column(
        String(20),
        server_default=text("'active'")
    )

    __table_args__ = (
        UniqueConstraint("doctor_id", "patient_id"),
    )