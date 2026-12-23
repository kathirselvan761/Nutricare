package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT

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

data class PatientProfileResponse(
    @SerializedName("id") val id: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null,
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

    @GET("api/patients/me/doctors")
    suspend fun getMyAssignedDoctors(): Response<PatientAssignedDoctorsResponse>

    @PUT("api/patients/me")
    suspend fun updateMyProfile(
        @Body request: PatientProfileUpdateRequest
    ): Response<PatientProfileResponse>

    @POST("api/patients/session/revoke")
    suspend fun revokeSession(): Response<SessionRevokeResponse>
}
