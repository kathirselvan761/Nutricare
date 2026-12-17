package com.example.nutricare.data.remote

import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.FoodCatalogResponse
import com.example.nutricare.model.FoodPredictionHistoryResponse
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.SyntheticFoodPredictionRequest
import com.example.nutricare.model.SyntheticFoodPredictionResponse
import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

data class DoctorRegisterRequest(
    @SerializedName("full_name") val fullName: String,
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("qualification") val qualification: String,
    @SerializedName("specialization") val specialization: String,
    @SerializedName("license_number") val licenseNumber: String
)

data class DoctorLoginRequest(
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String
)

data class DoctorSummaryResponse(
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("user_id") val userId: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("qualification") val qualification: String? = null,
    @SerializedName("specialization") val specialization: String? = null,
    @SerializedName("license_number") val licenseNumber: String? = null,
    @SerializedName("verification_status") val verificationStatus: String = "pending",
    @SerializedName("rejection_reason") val rejectionReason: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class DoctorRegisterResponse(
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("user_id") val userId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String = "bearer",
    @SerializedName("verification_status") val verificationStatus: String = "pending",
    @SerializedName("doctor") val doctor: DoctorSummaryResponse
)

data class DoctorAuthResponse(
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("user_id") val userId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String = "bearer",
    @SerializedName("verification_status") val verificationStatus: String = "approved",
    @SerializedName("doctor") val doctor: DoctorSummaryResponse
)

data class DoctorApprovalResponse(
    @SerializedName("message") val message: String,
    @SerializedName("doctor") val doctor: DoctorSummaryResponse
)

data class AssignedPatientResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("assigned_at") val assignedAt: String? = null,
    @SerializedName("assignment_status") val assignmentStatus: String = "active",
    @SerializedName("health_survey_completed") val healthSurveyCompleted: Boolean = false,
    @SerializedName("diet_survey_completed") val dietSurveyCompleted: Boolean = false
)

data class AssignedPatientDetailResponse(
    @SerializedName("patient") val patient: AssignedPatientResponse,
    @SerializedName("health_survey") val healthSurvey: HealthSurveyResponse? = null,
    @SerializedName("diet_survey") val dietSurvey: DietSurveyResponse? = null
)

data class PatientPreferenceResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("fitness_goal") val fitnessGoal: String? = null,
    @SerializedName("cuisine_preferences") val cuisinePreferences: List<String>? = null,
    @SerializedName("dietary_notes") val dietaryNotes: String? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("updated_at") val updatedAt: String? = null
)

data class PatientFoodLogResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("cuisine_type") val cuisineType: String? = null,
    @SerializedName("meal_category") val mealCategory: String,
    @SerializedName("consumed_at") val consumedAt: String,
    @SerializedName("quantity_value") val quantityValue: Double? = null,
    @SerializedName("quantity_unit") val quantityUnit: String? = null,
    @SerializedName("notes") val notes: String? = null
)

data class PatientWeeklyComplianceResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("iso_year") val isoYear: Int,
    @SerializedName("week_of_year") val weekOfYear: Int,
    @SerializedName("month") val month: Int,
    @SerializedName("health_compliance_rate") val healthComplianceRate: Double? = null,
    @SerializedName("previous_week_compliance") val previousWeekCompliance: Double? = null,
    @SerializedName("weekly_compliance_change") val weeklyComplianceChange: Double? = null,
    @SerializedName("compliance_rolling_3weeks") val complianceRolling3Weeks: Double? = null,
    @SerializedName("compliance_rolling_4weeks") val complianceRolling4Weeks: Double? = null,
    @SerializedName("compliance_std_4weeks") val complianceStd4Weeks: Double? = null
)

data class PatientQuarterlyHealthSnapshotResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("snapshot_year") val snapshotYear: Int,
    @SerializedName("quarter") val quarter: Int,
    @SerializedName("current_bmi") val currentBmi: Double,
    @SerializedName("previous_quarter_bmi") val previousQuarterBmi: Double? = null,
    @SerializedName("bmi_change") val bmiChange: Double? = null,
    @SerializedName("compliance_rate") val complianceRate: Double? = null,
    @SerializedName("condition_severity_change") val conditionSeverityChange: Double? = null,
    @SerializedName("nutritional_gap_score") val nutritionalGapScore: Double? = null,
    @SerializedName("health_trend") val healthTrend: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)

data class DoctorRecommendationMealRequest(
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("meal_time") val mealTime: String? = null,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double? = null,
    @SerializedName("unit") val unit: String? = null,
    @SerializedName("preparation_notes") val preparationNotes: String? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null,
    @SerializedName("sort_order") val sortOrder: Int? = null
)

data class DoctorRecommendationMealResponse(
    @SerializedName("id") val id: String,
    @SerializedName("recommendation_id") val recommendationId: String,
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("meal_time") val mealTime: String? = null,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double? = null,
    @SerializedName("unit") val unit: String? = null,
    @SerializedName("preparation_notes") val preparationNotes: String? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null,
    @SerializedName("sort_order") val sortOrder: Int = 0,
    @SerializedName("created_at") val createdAt: String? = null
)

data class DoctorRecommendationCreateRequest(
    @SerializedName("title") val title: String,
    @SerializedName("summary") val summary: String? = null,
    @SerializedName("dietary_objective") val dietaryObjective: String? = null,
    @SerializedName("start_date") val startDate: String? = null,
    @SerializedName("end_date") val endDate: String? = null,
    @SerializedName("doctor_comments") val doctorComments: String? = null,
    @SerializedName("source_analysis_id") val sourceAnalysisId: String? = null,
    @SerializedName("meals") val meals: List<DoctorRecommendationMealRequest> = emptyList()
)

data class DoctorRecommendationUpdateRequest(
    @SerializedName("title") val title: String? = null,
    @SerializedName("summary") val summary: String? = null,
    @SerializedName("dietary_objective") val dietaryObjective: String? = null,
    @SerializedName("start_date") val startDate: String? = null,
    @SerializedName("end_date") val endDate: String? = null,
    @SerializedName("doctor_comments") val doctorComments: String? = null,
    @SerializedName("meals") val meals: List<DoctorRecommendationMealRequest>? = null
)

data class DoctorRecommendationResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("doctor_id") val doctorId: String,
    @SerializedName("title") val title: String,
    @SerializedName("summary") val summary: String? = null,
    @SerializedName("dietary_objective") val dietaryObjective: String? = null,
    @SerializedName("start_date") val startDate: String? = null,
    @SerializedName("end_date") val endDate: String? = null,
    @SerializedName("status") val status: String,
    @SerializedName("doctor_comments") val doctorComments: String? = null,
    @SerializedName("source_analysis_id") val sourceAnalysisId: String? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("updated_at") val updatedAt: String? = null,
    @SerializedName("submitted_at") val submittedAt: String? = null,
    @SerializedName("meals") val meals: List<DoctorRecommendationMealResponse> = emptyList()
)

data class NutritionalSuggestionItemResponse(
    @SerializedName("id") val id: String,
    @SerializedName("food_id") val foodId: String,
    @SerializedName("food_code") val foodCode: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("cuisine") val cuisine: String,
    @SerializedName("serving_size") val servingSize: String,
    @SerializedName("meal_category") val mealCategory: String,
    @SerializedName("calories") val calories: Double,
    @SerializedName("protein_g") val proteinG: Double,
    @SerializedName("carbs_g") val carbsG: Double,
    @SerializedName("fat_g") val fatG: Double,
    @SerializedName("fibre_g") val fibreG: Double,
    @SerializedName("sugar_g") val sugarG: Double? = null,
    @SerializedName("sodium_mg") val sodiumMg: Double? = null,
    @SerializedName("dietary_category") val dietaryCategory: String,
    @SerializedName("allergens") val allergens: List<String> = emptyList(),
    @SerializedName("ingredients") val ingredients: List<String> = emptyList(),
    @SerializedName("score") val score: Double,
    @SerializedName("review_status") val reviewStatus: String,
    @SerializedName("explanation") val explanation: String,
    @SerializedName("limitations") val limitations: String? = null,
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("source_reference") val sourceReference: String
)

data class NutritionalMealGroupResponse(
    @SerializedName("meal_category") val mealCategory: String,
    @SerializedName("items") val items: List<NutritionalSuggestionItemResponse> = emptyList(),
    @SerializedName("empty_message") val emptyMessage: String? = null
)

data class NutritionalAnalysisResponse(
    @SerializedName("analysis_id") val analysisId: String,
    @SerializedName("suggestion_id") val suggestionId: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("engine_version") val engineVersion: String,
    @SerializedName("data_completeness") val dataCompleteness: String,
    @SerializedName("missing_fields") val missingFields: List<String> = emptyList(),
    @SerializedName("bmi") val bmi: Double? = null,
    @SerializedName("excluded_categories") val excludedCategories: List<String> = emptyList(),
    @SerializedName("overall_review_status") val overallReviewStatus: String,
    @SerializedName("patient_summary") val patientSummary: Map<String, Any?> = emptyMap(),
    @SerializedName("meal_groups") val mealGroups: List<NutritionalMealGroupResponse> = emptyList(),
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("clinical_disclaimer") val clinicalDisclaimer: String = ""
)

interface DoctorApiService {
    @POST("api/doctors/register")
    suspend fun registerDoctor(
        @Body request: DoctorRegisterRequest
    ): Response<DoctorRegisterResponse>

    @POST("api/doctors/login")
    suspend fun loginDoctor(
        @Body request: DoctorLoginRequest
    ): Response<DoctorAuthResponse>

    @POST("api/doctors/logout")
    suspend fun logoutDoctor(): Response<SessionRevokeResponse>

    @GET("api/doctors/me")
    suspend fun getMyDoctorProfile(): Response<DoctorSummaryResponse>

    @GET("api/doctors/patients")
    suspend fun getAssignedPatients(): Response<List<AssignedPatientResponse>>

    @GET("api/doctors/patients/{patient_id}")
    suspend fun getAssignedPatientDetails(
        @Path("patient_id") patientId: String
    ): Response<AssignedPatientDetailResponse>

    @GET("api/doctors/patients/{patient_id}/health-survey")
    suspend fun getAssignedPatientHealthSurvey(
        @Path("patient_id") patientId: String
    ): Response<HealthSurveyResponse>

    @GET("api/doctors/patients/{patient_id}/diet-survey")
    suspend fun getAssignedPatientDietSurvey(
        @Path("patient_id") patientId: String
    ): Response<DietSurveyResponse>

    @GET("api/doctors/patients/{patient_id}/preferences")
    suspend fun getAssignedPatientPreferences(
        @Path("patient_id") patientId: String
    ): Response<PatientPreferenceResponse>

    @GET("api/doctors/patients/{patient_id}/food-logs")
    suspend fun getAssignedPatientFoodLogs(
        @Path("patient_id") patientId: String
    ): Response<List<PatientFoodLogResponse>>

    @GET("api/doctors/patients/{patient_id}/compliance-history")
    suspend fun getAssignedPatientComplianceHistory(
        @Path("patient_id") patientId: String
    ): Response<List<PatientWeeklyComplianceResponse>>

    @GET("api/doctors/patients/{patient_id}/health-snapshots")
    suspend fun getAssignedPatientHealthSnapshots(
        @Path("patient_id") patientId: String
    ): Response<List<PatientQuarterlyHealthSnapshotResponse>>

    @GET("api/doctors/patients/{patient_id}/ai-research/food-predictions")
    suspend fun getAssignedPatientFoodResearchPredictions(
        @Path("patient_id") patientId: String,
        @Query("limit") limit: Int = 20,
        @Query("offset") offset: Int = 0
    ): Response<FoodPredictionHistoryResponse>

    @POST("api/doctors/patients/{patient_id}/recommendations")
    suspend fun createPatientRecommendation(
        @Path("patient_id") patientId: String,
        @Body request: DoctorRecommendationCreateRequest
    ): Response<DoctorRecommendationResponse>

    @GET("api/doctors/patients/{patient_id}/recommendations")
    suspend fun listPatientRecommendations(
        @Path("patient_id") patientId: String
    ): Response<List<DoctorRecommendationResponse>>

    @GET("api/doctors/patients/{patient_id}/recommendations/{recommendation_id}")
    suspend fun getPatientRecommendation(
        @Path("patient_id") patientId: String,
        @Path("recommendation_id") recommendationId: String
    ): Response<DoctorRecommendationResponse>

    @PUT("api/doctors/patients/{patient_id}/recommendations/{recommendation_id}")
    suspend fun updatePatientRecommendation(
        @Path("patient_id") patientId: String,
        @Path("recommendation_id") recommendationId: String,
        @Body request: DoctorRecommendationUpdateRequest
    ): Response<DoctorRecommendationResponse>

    @POST("api/doctors/patients/{patient_id}/recommendations/{recommendation_id}/submit")
    suspend fun submitPatientRecommendation(
        @Path("patient_id") patientId: String,
        @Path("recommendation_id") recommendationId: String
    ): Response<DoctorRecommendationResponse>

    @POST("api/doctors/patients/{patient_id}/nutritional-analysis")
    suspend fun runPatientNutritionalAnalysis(
        @Path("patient_id") patientId: String
    ): Response<NutritionalAnalysisResponse>

    @GET("api/doctors/patients/{patient_id}/nutritional-analysis")
    suspend fun getPatientNutritionalAnalysis(
        @Path("patient_id") patientId: String
    ): Response<NutritionalAnalysisResponse>

    @GET("api/ai/research/food-catalog")
    suspend fun getSyntheticFoodCatalog(): Response<FoodCatalogResponse>

    @POST("api/ai/research/food-prediction")
    suspend fun runSyntheticFoodPrediction(
        @Body request: SyntheticFoodPredictionRequest
    ): Response<SyntheticFoodPredictionResponse>
}
