package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

data class FoodLogCreateRequest(
    @SerializedName("meal_date") val mealDate: String,
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double,
    @SerializedName("quantity_unit") val quantityUnit: String = "g",
    @SerializedName("preparation_method") val preparationMethod: String? = null
)

data class FoodLogResponseDto(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("meal_date") val mealDate: String,
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double,
    @SerializedName("quantity_unit") val quantityUnit: String,
    @SerializedName("preparation_method") val preparationMethod: String? = null,
    @SerializedName("created_at") val createdAt: String
)

enum class FoodActionCategory(val wireValue: String, val label: String) {
    RETAIN("RETAIN_CANDIDATE", "Retain"),
    MODIFY("MODIFY_CANDIDATE", "Modify"),
    REDUCE("REDUCE_CANDIDATE", "Reduce"),
    REPLACE("REPLACE_CANDIDATE", "Replace"),
    BLOCK("BLOCK_OR_AVOID", "Block / Avoid");

    companion object {
        fun fromWire(value: String?): FoodActionCategory {
            return entries.firstOrNull { it.wireValue == value } ?: BLOCK
        }
    }
}

data class FoodActionSuggestionDto(
    @SerializedName("id") val id: String,
    @SerializedName("analysis_id") val analysisId: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("recommended_action") val recommendedAction: String,
    @SerializedName("review_status") val reviewStatus: String,
    @SerializedName("reason") val reason: String? = null,
    @SerializedName("warnings") val warnings: List<String> = emptyList(),
    @SerializedName("modifications") val modifications: List<String> = emptyList(),
    @SerializedName("alternatives") val alternatives: List<Map<String, Any>> = emptyList(),
    @SerializedName("evidence_status") val evidenceStatus: String = "SYNTHETIC_TEST_RULE",
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("created_at") val createdAt: String = ""
)

data class FoodAnalysisRecordDto(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("food_log_id") val foodLogId: String? = null,
    @SerializedName("query_text") val queryText: String? = null,
    @SerializedName("detected_language") val detectedLanguage: String = "english",
    @SerializedName("matched_food_id") val matchedFoodId: String? = null,
    @SerializedName("nutrition_summary") val nutritionSummary: Map<String, Any> = emptyMap(),
    @SerializedName("missing_information") val missingInformation: List<String> = emptyList(),
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("actions") val actions: List<FoodActionSuggestionDto> = emptyList()
)

data class PatientCompleteAnalysisRequest(
    @SerializedName("query") val query: String,
    @SerializedName("plan_scope") val planScope: String = "daily",
    @SerializedName("language") val language: String = "auto",
    @SerializedName("submit_for_doctor_review") val submitForDoctorReview: Boolean = true,
    @SerializedName("use_verified_synthetic_profile_if_incomplete") val allowSyntheticFallback: Boolean = false
)

data class PatientCompleteAnalysisResultDto(
    @SerializedName("analysis_id") val analysisId: String,
    @SerializedName("meal_plan_id") val mealPlanId: String,
    @SerializedName("review_request_id") val reviewRequestId: String? = null,
    @SerializedName("approval_state") val approvalState: String,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("patient_facing_rag_allowed") val patientFacingRagAllowed: Boolean = false,
    @SerializedName("live_ml_predictions_allowed") val liveMlPredictionsAllowed: Boolean = false
)

data class MealPlanItemDto(
    @SerializedName("id") val id: String,
    @SerializedName("meal_plan_id") val mealPlanId: String,
    @SerializedName("day_number") val dayNumber: Int,
    @SerializedName("meal_slot") val mealSlot: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("food_id") val foodId: String? = null,
    @SerializedName("portion_description") val portionDescription: String? = null,
    @SerializedName("notes") val notes: String? = null,
    @SerializedName("allergen_safety_status") val allergenSafetyStatus: String = "NOT_ESTABLISHED"
)

data class EducationalMealPlanDto(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("plan_scope") val planScope: String,
    @SerializedName("status") val status: String,
    @SerializedName("language") val language: String,
    @SerializedName("source_mode") val sourceMode: String,
    @SerializedName("safety_warnings") val safetyWarnings: List<String> = emptyList(),
    @SerializedName("disclaimer") val disclaimer: String,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("patient_release_allowed") val patientReleaseAllowed: Boolean = false,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("items") val items: List<MealPlanItemDto> = emptyList()
)

data class DietaryMonitoringCreateRequest(
    @SerializedName("log_date") val logDate: String,
    @SerializedName("water_intake_ml") val waterIntakeMl: Int,
    @SerializedName("activity_minutes") val activityMinutes: Int,
    @SerializedName("symptoms_notes") val symptomsNotes: String? = null,
    @SerializedName("planned_meals") val plannedMeals: List<Map<String, Any>> = emptyList(),
    @SerializedName("completed_meals") val completedMeals: List<Map<String, Any>> = emptyList()
)

data class DietaryMonitoringDto(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("log_date") val logDate: String,
    @SerializedName("water_intake_ml") val waterIntakeMl: Int,
    @SerializedName("activity_minutes") val activityMinutes: Int,
    @SerializedName("symptoms_notes") val symptomsNotes: String? = null,
    @SerializedName("meal_completion_rate") val mealCompletionRate: Double? = null,
    @SerializedName("experimental_ml_predictions_used") val experimentalMlPredictionsUsed: Boolean = false,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("created_at") val createdAt: String = ""
)

data class DoctorReviewDecisionDto(
    @SerializedName("id") val id: String,
    @SerializedName("review_request_id") val reviewRequestId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("decision") val decision: String,
    @SerializedName("clinical_notes") val clinicalNotes: String,
    @SerializedName("requested_modifications") val requestedModifications: List<String> = emptyList(),
    @SerializedName("patient_release_allowed") val patientReleaseAllowed: Boolean = false,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("decided_at") val decidedAt: String = ""
)

data class DoctorReviewRequestDto(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("assigned_doctor_id") val assignedDoctorId: String? = null,
    @SerializedName("analysis_id") val analysisId: String? = null,
    @SerializedName("meal_plan_id") val mealPlanId: String? = null,
    @SerializedName("approval_state") val approvalState: String,
    @SerializedName("patient_release_allowed") val patientReleaseAllowed: Boolean = false,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("pending_action_count") val pendingActionCount: Int = 0,
    @SerializedName("blocked_food_count") val blockedFoodCount: Int = 0,
    @SerializedName("checklist") val checklist: List<String> = emptyList(),
    @SerializedName("missing_information") val missingInformation: List<String> = emptyList(),
    @SerializedName("patient_notes") val patientNotes: String? = null,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("updated_at") val updatedAt: String = "",
    @SerializedName("decision") val decision: DoctorReviewDecisionDto? = null
)

data class DoctorReviewDecisionCreateRequest(
    @SerializedName("decision") val decision: String,
    @SerializedName("clinical_notes") val clinicalNotes: String,
    @SerializedName("requested_modifications") val requestedModifications: List<String> = emptyList()
)

data class NotificationCreateRequest(
    @SerializedName("notification_type") val notificationType: String,
    @SerializedName("title") val title: String,
    @SerializedName("message") val message: String,
    @SerializedName("lock_screen_safe_summary") val lockScreenSafeSummary: String? = null,
    @SerializedName("dedup_key") val dedupKey: String? = null
)

data class NotificationDto(
    @SerializedName("id") val id: String,
    @SerializedName("user_id") val userId: String,
    @SerializedName("notification_type") val notificationType: String,
    @SerializedName("title") val title: String,
    @SerializedName("message") val message: String,
    @SerializedName("lock_screen_safe_summary") val lockScreenSafeSummary: String,
    @SerializedName("dedup_key") val dedupKey: String? = null,
    @SerializedName("is_read") val isRead: Boolean = false,
    @SerializedName("is_cancelled") val isCancelled: Boolean = false,
    @SerializedName("scheduled_for") val scheduledFor: String? = null,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("read_at") val readAt: String? = null
)

data class NotificationPreferenceUpdateRequest(
    @SerializedName("meal_reminders_enabled") val mealRemindersEnabled: Boolean? = null,
    @SerializedName("water_reminders_enabled") val waterRemindersEnabled: Boolean? = null,
    @SerializedName("food_log_reminders_enabled") val foodLogRemindersEnabled: Boolean? = null,
    @SerializedName("doctor_updates_enabled") val doctorUpdatesEnabled: Boolean? = null,
    @SerializedName("quiet_hours_start") val quietHoursStart: String? = null,
    @SerializedName("quiet_hours_end") val quietHoursEnd: String? = null
)

data class NotificationPreferenceDto(
    @SerializedName("id") val id: String,
    @SerializedName("user_id") val userId: String,
    @SerializedName("meal_reminders_enabled") val mealRemindersEnabled: Boolean = true,
    @SerializedName("water_reminders_enabled") val waterRemindersEnabled: Boolean = true,
    @SerializedName("food_log_reminders_enabled") val foodLogRemindersEnabled: Boolean = true,
    @SerializedName("doctor_updates_enabled") val doctorUpdatesEnabled: Boolean = true,
    @SerializedName("quiet_hours_start") val quietHoursStart: String? = null,
    @SerializedName("quiet_hours_end") val quietHoursEnd: String? = null,
    @SerializedName("updated_at") val updatedAt: String = ""
)

data class MLStatusDto(
    @SerializedName("service_status") val serviceStatus: String = "unknown",
    @SerializedName("total_models") val totalModels: Int = 3,
    @SerializedName("loaded_models") val loadedModels: Int = 0,
    @SerializedName("total_input_features") val totalInputFeatures: Int = 50,
    @SerializedName("models") val models: Map<String, Map<String, Any>> = emptyMap(),
    @SerializedName("educational_notes") val educationalNotes: Map<String, String> = emptyMap(),
    @SerializedName("research_proxy_enabled") val researchProxyEnabled: Boolean = false,
    @SerializedName("live_patient_ml_predictions_allowed") val livePatientMlPredictionsAllowed: Boolean = false,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false
)

data class MLSyntheticCombinedRequestDto(
    @SerializedName("synthetic_data") val syntheticData: Boolean = true,
    @SerializedName("food") val food: Map<String, Any>,
    @SerializedName("compliance") val compliance: Map<String, Any>,
    @SerializedName("health") val health: Map<String, Any>
)

data class MLSinglePredictionDto(
    @SerializedName("status") val status: String = "",
    @SerializedName("model") val model: String = "",
    @SerializedName("prediction") val prediction: Any? = null,
    @SerializedName("input_feature_count") val inputFeatureCount: Int = 0,
    @SerializedName("class_probabilities") val classProbabilities: Map<String, Double>? = null,
    @SerializedName("interpretation") val interpretation: String = "",
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("patient_consumption_allowed") val patientConsumptionAllowed: Boolean = false
)

data class MLSyntheticCombinedResultDto(
    @SerializedName("status") val status: String = "",
    @SerializedName("mode") val mode: String = "RESEARCH_ONLY",
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false,
    @SerializedName("live_patient_ml_predictions_allowed") val livePatientMlPredictionsAllowed: Boolean = false,
    @SerializedName("patient_consumption_allowed") val patientConsumptionAllowed: Boolean = false,
    @SerializedName("food_recommendation") val foodRecommendation: MLSinglePredictionDto? = null,
    @SerializedName("dietary_compliance") val dietaryCompliance: MLSinglePredictionDto? = null,
    @SerializedName("health_trend") val healthTrend: MLSinglePredictionDto? = null
)

data class ExplainDiseaseRequestDto(
    @SerializedName("disease") val disease: String,
    @SerializedName("language") val language: String = "english"
)

data class DiseaseExplanationDto(
    @SerializedName("status") val status: String = "",
    @SerializedName("disease_name") val diseaseName: String = "",
    @SerializedName("description") val description: String? = null,
    @SerializedName("general_mechanism") val generalMechanism: String? = null,
    @SerializedName("nutrition_considerations") val nutritionConsiderations: List<Any>? = null,
    @SerializedName("source_reference") val sourceReference: String? = null,
    @SerializedName("review_status") val reviewStatus: String? = null,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false
)

data class FoodAlternativesRequestDto(
    @SerializedName("food_name") val foodName: String,
    @SerializedName("use_verified_synthetic_profile_if_incomplete") val allowSyntheticFallback: Boolean = true
)

data class FoodAlternativesResultDto(
    @SerializedName("status") val status: String = "",
    @SerializedName("current_food") val currentFood: String = "",
    @SerializedName("alternatives") val alternatives: List<Map<String, Any>> = emptyList(),
    @SerializedName("doctor_review_required") val doctorReviewRequired: Boolean = true,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean = false
)

interface NutritionApiService {
    @POST("api/nutrition/food-logs")
    suspend fun createFoodLog(@Body request: FoodLogCreateRequest): Response<FoodLogResponseDto>

    @GET("api/nutrition/food-logs")
    suspend fun listFoodLogs(): Response<List<FoodLogResponseDto>>

    @POST("api/nutrition/complete-analysis")
    suspend fun runCompleteAnalysis(@Body request: PatientCompleteAnalysisRequest): Response<PatientCompleteAnalysisResultDto>

    @GET("api/nutrition/analysis")
    suspend fun listFoodAnalyses(): Response<List<FoodAnalysisRecordDto>>

    @GET("api/nutrition/meal-plans")
    suspend fun listMealPlans(): Response<List<EducationalMealPlanDto>>

    @GET("api/nutrition/reviews")
    suspend fun listPatientReviews(): Response<List<DoctorReviewRequestDto>>

    @POST("api/nutrition/explain-disease")
    suspend fun explainDisease(@Body request: ExplainDiseaseRequestDto): Response<DiseaseExplanationDto>

    @POST("api/nutrition/food-alternatives")
    suspend fun getFoodAlternatives(@Body request: FoodAlternativesRequestDto): Response<FoodAlternativesResultDto>

    @GET("api/ml/status")
    suspend fun getMlStatus(): Response<MLStatusDto>

    @POST("api/ml/research/predict/all")
    suspend fun predictAllSynthetic(@Body request: MLSyntheticCombinedRequestDto): Response<MLSyntheticCombinedResultDto>

    @POST("api/monitoring/daily")
    suspend fun upsertDailyMonitoring(@Body request: DietaryMonitoringCreateRequest): Response<DietaryMonitoringDto>

    @GET("api/monitoring/daily")
    suspend fun listDailyMonitoring(): Response<List<DietaryMonitoringDto>>

    @GET("api/notifications")
    suspend fun listNotifications(): Response<List<NotificationDto>>

    @POST("api/notifications")
    suspend fun createNotification(@Body request: NotificationCreateRequest): Response<NotificationDto>

    @PATCH("api/notifications/{notification_id}/read")
    suspend fun markNotificationRead(@Path("notification_id") notificationId: String): Response<NotificationDto>

    @DELETE("api/notifications/{notification_id}")
    suspend fun cancelNotification(@Path("notification_id") notificationId: String): Response<NotificationDto>

    @GET("api/notifications/preferences")
    suspend fun getNotificationPreferences(): Response<NotificationPreferenceDto>

    @PUT("api/notifications/preferences")
    suspend fun updateNotificationPreferences(@Body request: NotificationPreferenceUpdateRequest): Response<NotificationPreferenceDto>
}
