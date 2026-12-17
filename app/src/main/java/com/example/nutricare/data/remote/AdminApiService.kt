package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

data class AdminLoginRequest(
    @SerializedName("email") val email: String,
    @SerializedName("password") val password: String
)

data class AdminProfileResponse(
    @SerializedName("id") val id: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("role") val role: String = "admin",
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("created_at") val createdAt: String? = null
)

data class AdminAuthResponse(
    @SerializedName("admin_id") val adminId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String = "bearer",
    @SerializedName("profile") val profile: AdminProfileResponse
)

data class AdminOverviewResponse(
    @SerializedName("admin_id") val adminId: String,
    @SerializedName("email") val email: String? = null,
    @SerializedName("role") val role: String,
    @SerializedName("total_patients") val totalPatients: Int,
    @SerializedName("total_health_surveys") val totalHealthSurveys: Int,
    @SerializedName("total_diet_surveys") val totalDietSurveys: Int
)

data class AdminPatientResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("full_name") val fullName: String? = null,
    @SerializedName("email") val email: String? = null,
    @SerializedName("phone_number") val phoneNumber: String? = null,
    @SerializedName("is_active") val isActive: Boolean = true,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("assigned_doctor_id") val assignedDoctorId: String? = null,
    @SerializedName("assigned_doctor_name") val assignedDoctorName: String? = null,
    @SerializedName("assigned_doctor_email") val assignedDoctorEmail: String? = null,
    @SerializedName("assignment_status") val assignmentStatus: String? = null,
    @SerializedName("health_survey_completed") val healthSurveyCompleted: Boolean = false,
    @SerializedName("diet_survey_completed") val dietSurveyCompleted: Boolean = false,
    @SerializedName("assigned_at") val assignedAt: String? = null
)

data class AdminAssignDoctorRequest(
    @SerializedName("doctor_id") val doctorId: String
)

data class AdminRejectDoctorRequest(
    @SerializedName("reason") val reason: String
)

data class AdminAssignDoctorResponse(
    @SerializedName("message") val message: String,
    @SerializedName("patient") val patient: AdminPatientResponse
)

interface AdminApiService {
    @POST("api/admin/login")
    suspend fun login(
        @Body request: AdminLoginRequest
    ): Response<AdminAuthResponse>

    @GET("api/admin/me")
    suspend fun getMyProfile(): Response<AdminProfileResponse>

    @GET("api/admin/overview")
    suspend fun getOverview(): Response<AdminOverviewResponse>

    @POST("api/admin/logout")
    suspend fun logout(): Response<SessionRevokeResponse>

    @GET("api/admin/doctors/pending")
    suspend fun getPendingDoctors(): Response<List<DoctorSummaryResponse>>

    @GET("api/admin/doctors/approved")
    suspend fun getApprovedDoctors(): Response<List<DoctorSummaryResponse>>

    @GET("api/admin/doctors/{doctor_id}")
    suspend fun getDoctorDetails(
        @Path("doctor_id") doctorId: String
    ): Response<DoctorSummaryResponse>

    @POST("api/admin/doctors/{doctor_id}/approve")
    suspend fun approveDoctor(
        @Path("doctor_id") doctorId: String
    ): Response<DoctorApprovalResponse>

    @POST("api/admin/doctors/{doctor_id}/reject")
    suspend fun rejectDoctor(
        @Path("doctor_id") doctorId: String,
        @Body request: AdminRejectDoctorRequest
    ): Response<DoctorApprovalResponse>

    @GET("api/admin/patients")
    suspend fun getRegisteredPatients(): Response<List<AdminPatientResponse>>

    @GET("api/admin/patients/{patient_id}")
    suspend fun getRegisteredPatientDetails(
        @Path("patient_id") patientId: String
    ): Response<AdminPatientResponse>

    @POST("api/admin/patients/{patient_id}/assign-doctor")
    suspend fun assignDoctorToPatient(
        @Path("patient_id") patientId: String,
        @Body request: AdminAssignDoctorRequest
    ): Response<AdminAssignDoctorResponse>
}
