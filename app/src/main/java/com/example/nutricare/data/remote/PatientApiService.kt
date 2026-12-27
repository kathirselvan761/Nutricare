package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

data class AnonymousPatientResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String
)

data class SessionRevokeResponse(
    @SerializedName("message") val message: String
)

data class PatientProfileUpdateRequest(
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null
)

data class PatientPhoneUpdateRequest(
    @SerializedName("phone_number") val phoneNumber: String
)

data class ChangePasswordRequest(
    @SerializedName("current_password") val currentPassword: String,
    @SerializedName("new_password") val newPassword: String,
    @SerializedName("confirm_new_password") val confirmNewPassword: String
)

data class PatientProfileResponse(
    @SerializedName("id") val id: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("phone_verified") val phoneVerified: Boolean = false,
    @SerializedName("role") val role: String = "patient",
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("health_survey_completed") val healthSurveyCompleted: Boolean = false,
    @SerializedName("diet_survey_completed") val dietSurveyCompleted: Boolean = false
)

data class AuthRegisterRequest(
    @SerializedName("full_name") val fullName: String,
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String,
    @SerializedName("phone_number") val phoneNumber: String? = null
)

data class AuthLoginRequest(
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String
)

data class AuthResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String = "bearer",
    @SerializedName("profile") val profile: PatientProfileResponse
)

data class PatientRecommendationMealResponse(
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("meal_time") val mealTime: String? = null,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double? = null,
    @SerializedName("unit") val unit: String? = null,
    @SerializedName("preparation_notes") val preparationNotes: String? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null,
    @SerializedName("sort_order") val sortOrder: Int = 0
)

data class PatientRecommendationResponse(
    @SerializedName("recommendation_id") val recommendationId: String,
    @SerializedName("title") val title: String,
    @SerializedName("summary") val summary: String? = null,
    @SerializedName("dietary_objective") val dietaryObjective: String? = null,
    @SerializedName("start_date") val startDate: String? = null,
    @SerializedName("end_date") val endDate: String? = null,
    @SerializedName("status") val status: String,
    @SerializedName("doctor_comments") val doctorComments: String? = null,
    @SerializedName("doctor_name") val doctorName: String? = null,
    @SerializedName("doctor_specialization") val doctorSpecialization: String? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("submitted_at") val submittedAt: String? = null,
    @SerializedName("meals") val meals: List<PatientRecommendationMealResponse> = emptyList()
)

interface PatientApiService {
    @POST("api/patients/anonymous")
    suspend fun createAnonymousPatient(): Response<AnonymousPatientResponse>

    @POST("api/auth/register")
    suspend fun register(
        @Body request: AuthRegisterRequest
    ): Response<AuthResponse>

    @POST("api/auth/login")
    suspend fun login(
        @Body request: AuthLoginRequest
    ): Response<AuthResponse>

    @POST("api/auth/link-anonymous")
    suspend fun linkAnonymous(
        @Body request: AuthRegisterRequest
    ): Response<AuthResponse>

    @GET("api/patients/me")
    suspend fun getMyProfile(): Response<PatientProfileResponse>

    @PUT("api/patients/me")
    suspend fun updateMyProfile(
        @Body request: PatientProfileUpdateRequest
    ): Response<PatientProfileResponse>

    @PUT("api/patients/me/phone")
    suspend fun updateMyPhoneNumber(
        @Body request: PatientPhoneUpdateRequest
    ): Response<PatientProfileResponse>

    @POST("api/auth/change-password")
    suspend fun changePassword(
        @Body request: ChangePasswordRequest
    ): Response<SessionRevokeResponse>

    @POST("api/patients/session/revoke")
    suspend fun revokeSession(): Response<SessionRevokeResponse>

    @GET("api/patients/me/recommendations")
    suspend fun getMyRecommendations(): Response<List<PatientRecommendationResponse>>

    @GET("api/patients/me/recommendations/{recommendation_id}")
    suspend fun getMyRecommendation(
        @Path("recommendation_id") recommendationId: String
    ): Response<PatientRecommendationResponse>
}
