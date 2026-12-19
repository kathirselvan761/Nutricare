from app.schemas.diet_survey import (
    DietSurveyCreate,
    DietSurveyResponse,
    DietSurveyUpdate,
    MealData
)
from app.schemas.doctor import (
    AssignedPatientDetailResponse,
    AssignedPatientResponse,
    DoctorApprovalResponse,
    DoctorAuthResponse,
    DoctorLoginRequest,
    DoctorRegisterRequest,
    DoctorRegisterResponse,
    DoctorSummaryResponse
)
from app.schemas.admin import (
    AdminAuthResponse,
    AdminLoginRequest,
    AdminOverviewResponse,
    AdminProfileResponse
)
from app.schemas.auth import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse
)
from app.schemas.patient import (
    AnonymousPatientResponse,
    PatientProfileResponse,
    PatientProfileUpdate,
    SessionRevokeResponse
)
from app.schemas.health_survey import (
    HealthSurveyCreate,
    HealthSurveyResponse,
    HealthSurveyUpdate
)
from app.schemas.end_to_end import (
    DietaryMonitoringCreate,
    DietaryMonitoringResponse,
    DoctorPatientAssignmentCreate,
    DoctorReviewDecisionCreate,
    DoctorReviewDecisionResponse,
    DoctorReviewRequestCreate,
    DoctorReviewRequestResponse,
    EducationalMealPlanResponse,
    FoodActionSuggestionResponse,
    FoodAnalysisRecordResponse,
    FoodLogCreate,
    FoodLogResponse,
    IntegratedFoodAnalysisRequest,
    MealPlanItemResponse,
    NotificationCreate,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.schemas.ml_proxy import (
    ExplainDiseaseRequest,
    ExplainFoodRequest,
    FoodAlternativesRequest,
    GenerateMealPlanRequest,
    MLSyntheticCombinedPredictionRequest,
    MLSyntheticSinglePredictionRequest,
)