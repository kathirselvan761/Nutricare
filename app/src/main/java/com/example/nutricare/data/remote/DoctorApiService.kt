package com.example.nutricare.data.remote

import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.HealthSurveyResponse
import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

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
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("active_patient_count") val activePatientCount: Int = 0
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

data class DoctorPatientFoodAnalysisResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("food_logs") val foodLogs: List<FoodLogResponseDto> = emptyList(),
    @SerializedName("analyses") val analyses: List<FoodAnalysisRecordDto> = emptyList()
)

data class DoctorGenerateRecommendationResponse(
    @SerializedName("analysis_id") val analysisId: String,
    @SerializedName("meal_plan_id") val mealPlanId: String,
    @SerializedName("review_request_id") val reviewRequestId: String? = null,
    @SerializedName("action_count") val actionCount: Int = 0,
    @SerializedName("meal_item_count") val mealItemCount: Int = 0,
    @SerializedName("approval_state") val approvalState: String = "PENDING_DOCTOR_REVIEW"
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

    @GET("api/doctors/patients/{patient_id}/food-analysis")
    suspend fun getAssignedPatientFoodAnalysis(
        @Path("patient_id") patientId: String
    ): Response<DoctorPatientFoodAnalysisResponse>

    @GET("api/doctors/reviews")
    suspend fun listDoctorReviews(): Response<List<DoctorReviewRequestDto>>

    @GET("api/doctors/reviews/history")
    suspend fun listDoctorReviewHistory(): Response<List<DoctorReviewRequestDto>>

    @POST("api/doctors/reviews/{review_id}/decision")
    suspend fun submitReviewDecision(
        @Path("review_id") reviewId: String,
        @Body request: DoctorReviewDecisionCreateRequest
    ): Response<DoctorReviewRequestDto>

    @POST("api/doctors/patients/{patient_id}/generate-recommendation")
    suspend fun generatePatientRecommendation(
        @Path("patient_id") patientId: String
    ): Response<DoctorGenerateRecommendationResponse>
}
