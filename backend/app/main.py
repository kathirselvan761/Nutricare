import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import engine, Base
from app.routers.admin import router as admin_router
from app.routers.ai import router as ai_router
from app.routers.ai_prediction import router as ai_prediction_router
from app.routers.auth import router as auth_router
from app.routers.diet_survey import router as diet_survey_router
from app.routers.doctor import router as doctor_router
from app.routers.health_survey import router as health_survey_router
from app.routers.historical import router as historical_router
from app.routers.notification import router as notification_router
from app.routers.nutrition import router as nutrition_router
from app.routers.patient import router as patient_router

from app.models import (
    User,
    Doctor,
    HealthSurvey,
    DietSurvey,
    DoctorPatientAssignment,
    PatientSession,
    AiPrediction,
    PatientPreference,
    PatientFoodLog,
    PatientWeeklyCompliance,
    PatientQuarterlyHealthSnapshot,
    Notification,
    NotificationPreference,
    DeviceToken,
    DoctorDietaryRecommendation,
    DoctorRecommendationMeal,
    NutritionalFood,
    NutritionalAnalysisHistory,
    NutritionalSuggestion,
    NutritionalSuggestionItem,
)

app = FastAPI(
    title="NutriCare AI API",
    description="Backend API for NutriCare AI",
    version="1.0.0"
)

# CORS Configuration
allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register existing API routers
app.include_router(admin_router)
app.include_router(ai_router)
app.include_router(ai_prediction_router)
app.include_router(auth_router)
app.include_router(diet_survey_router)
app.include_router(doctor_router)
app.include_router(health_survey_router)
app.include_router(historical_router)
app.include_router(notification_router)
app.include_router(nutrition_router)
app.include_router(patient_router)


# Root endpoint
@app.get("/")
def home():
    return {
        "message": "Welcome to NutriCare AI Backend",
        "status": "running"
    }


# Health check endpoint for Render
@app.get("/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected"
            }
        )


# Database tables endpoint
@app.get("/database/tables")
def database_tables():
    return {
        "tables": list(Base.metadata.tables.keys()),
        "total": len(Base.metadata.tables)
    }