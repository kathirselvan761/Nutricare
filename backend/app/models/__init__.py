from app.models.user import User
from app.models.doctor import Doctor
from app.models.health_survey import HealthSurvey
from app.models.diet_survey import DietSurvey
from app.models.doctor_patient_assignment import DoctorPatientAssignment
from app.models.patient_session import PatientSession
from app.models.ai_prediction import AiPrediction
from app.models.historical import (
    PatientPreference,
    PatientFoodLog,
    PatientWeeklyCompliance,
    PatientQuarterlyHealthSnapshot,
)
from app.models.notification import (
    DeviceToken,
    Notification,
    NotificationPreference,
)
from app.models.doctor_recommendation import (
    DoctorDietaryRecommendation,
    DoctorRecommendationMeal,
)
from app.models.nutritional_engine import (
    NutritionalAnalysisHistory,
    NutritionalFood,
    NutritionalSuggestion,
    NutritionalSuggestionItem,
)