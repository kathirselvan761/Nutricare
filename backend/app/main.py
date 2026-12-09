from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine, Base
from app.routers.auth import router as auth_router
from app.routers.diet_survey import router as diet_survey_router
from app.routers.health_survey import router as health_survey_router
from app.routers.patient import router as patient_router

from app.models import (
    User,
    Doctor,
    HealthSurvey,
    DietSurvey,
    DoctorPatientAssignment,
    PatientSession
)

app = FastAPI(
    title="NutriCare AI API",
    description="Backend API for NutriCare AI",
    version="1.0.0"
)
app.include_router(auth_router)
app.include_router(diet_survey_router)
app.include_router(health_survey_router)
app.include_router(patient_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to NutriCare AI Backend",
        "status": "running"
    }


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


@app.get("/database/tables")
def database_tables():
    return {
        "tables": list(Base.metadata.tables.keys()),
        "total": len(Base.metadata.tables)
    }