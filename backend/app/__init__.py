from fastapi import FastAPI

from app.database import engine, Base

# Import all SQLAlchemy models
from app.models import (
    User,
    Doctor,
    HealthSurvey,
    DietSurvey,
    DoctorPatientAssignment
)

from sqlalchemy import text

app = FastAPI(
    title="NutriCare AI API",
    description="Backend API for NutriCare AI",
    version="1.0.0"
)


# Home API
@app.get("/")
def home():
    return {
        "message": "Welcome to NutriCare AI Backend",
        "status": "running"
    }


# Database health check
@app.get("/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }


# Verify registered SQLAlchemy models
@app.get("/database/tables")
def database_tables():
    return {
        "tables": list(Base.metadata.tables.keys()),
        "total": len(Base.metadata.tables)
    }