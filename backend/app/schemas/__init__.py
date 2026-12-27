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
    AdminAssignDoctorRequest,
    AdminAssignDoctorResponse,
    AdminAuthResponse,
    AdminEngineStatusResponse,
    AdminLoginRequest,
    AdminOverviewResponse,
    AdminPatientDetailResponse,
    AdminPatientSummaryResponse,
    AdminProfileResponse,
    AdminRecommendationActivityItem,
    AdminRecommendationActivityResponse,
    AdminRejectDoctorRequest,
)
from app.schemas.ai_prediction import (
    FoodCatalogResponse,
    FoodPredictionHistoryItem,
    FoodPredictionHistoryResponse,
    FoodPredictionResult,
    ResearchPredictionRequest,
    ResearchPredictionResponse,
    SyntheticFoodPredictionRequest,
    SyntheticFoodPredictionResponse,
)
from app.schemas.auth import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    ChangePasswordRequest,
)
from app.schemas.patient import (
    AnonymousPatientResponse,
    PatientPhoneUpdateRequest,
    PatientProfileResponse,
    PatientProfileUpdate,
    SessionRevokeResponse
)
from app.schemas.health_survey import (
    HealthSurveyCreate,
    HealthSurveyResponse,
    HealthSurveyUpdate
)
from app.schemas.historical import (
    PatientFoodLogCreate,
    PatientFoodLogResponse,
    PatientPreferenceResponse,
    PatientPreferenceUpsert,
    PatientQuarterlyHealthSnapshotResponse,
    PatientWeeklyComplianceResponse,
)
from app.schemas.notification import (
    DeviceTokenDeactivateRequest,
    DeviceTokenRegisterRequest,
    DeviceTokenResponse,
    NotificationCreateRequest,
    NotificationListResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpsert,
    NotificationResponse,
    UnreadCountResponse,
)
from app.schemas.doctor_recommendation import (
    DoctorRecommendationCreateRequest,
    DoctorRecommendationMealInput,
    DoctorRecommendationMealResponse,
    DoctorRecommendationResponse,
    DoctorRecommendationUpdateRequest,
    PatientRecommendationMealResponse,
    PatientRecommendationResponse,
)