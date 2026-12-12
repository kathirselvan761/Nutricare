package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

data class DoctorRegisterRequest(
    @SerializedName("full_name") val fullName: String,
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("qualification") val qualification: String,
    @SerializedName("specialization") val specialization: String,
    @SerializedName("license_number") val licenseNumber: String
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

data class DoctorApprovalResponse(
    @SerializedName("message") val message: String,
    @SerializedName("doctor") val doctor: DoctorSummaryResponse
)

interface DoctorApiService {
    @POST("api/doctors/register")
    suspend fun registerDoctor(
        @Body request: DoctorRegisterRequest
    ): Response<DoctorRegisterResponse>

    @GET("api/doctors/me")
    suspend fun getMyDoctorProfile(): Response<DoctorSummaryResponse>
}
