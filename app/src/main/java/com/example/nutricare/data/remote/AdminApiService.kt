package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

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
    @SerializedName("total_diet_surveys") val totalDietSurveys: Int,
    @SerializedName("total_active_patients") val totalActivePatients: Int = 0,
    @SerializedName("total_approved_doctors") val totalApprovedDoctors: Int = 0,
    @SerializedName("assigned_patients") val assignedPatients: Int = 0,
    @SerializedName("unassigned_patients") val unassignedPatients: Int = 0,
    @SerializedName("active_assignments") val activeAssignments: Int = 0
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
        @Path("doctor_id") doctorId: String
    ): Response<DoctorApprovalResponse>

    @GET("api/admin/patients")
    suspend fun getPatients(
        @Query("search") search: String? = null,
        @Query("filter") filter: String = "all",
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 50
    ): Response<AdminPatientListResponse>

    @GET("api/admin/assignments")
    suspend fun getAssignments(
        @Query("status") status: String = "all",
        @Query("doctor_id") doctorId: String? = null,
        @Query("patient_id") patientId: String? = null,
        @Query("search") search: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 50
    ): Response<AssignmentListResponse>

    @GET("api/admin/doctors/{doctor_id}/patients")
    suspend fun getDoctorAssignedPatients(
        @Path("doctor_id") doctorId: String
    ): Response<DoctorAssignedPatientsResponse>

    @POST("api/admin/assignments")
    suspend fun assignPatient(
        @Body request: AssignmentCreateRequest
    ): Response<AssignmentCreateResponse>

    @PATCH("api/admin/assignments/{assignment_id}/reassign")
    suspend fun reassignPatient(
        @Path("assignment_id") assignmentId: String,
        @Body request: AssignmentReassignRequest
    ): Response<AssignmentReassignResponse>

    @PATCH("api/admin/assignments/{assignment_id}/unassign")
    suspend fun unassignPatient(
        @Path("assignment_id") assignmentId: String
    ): Response<AssignmentCreateResponse>
}
