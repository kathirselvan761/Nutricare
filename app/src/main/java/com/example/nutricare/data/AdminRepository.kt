package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.AdminApiService
import com.example.nutricare.data.remote.AdminAssignDoctorRequest
import com.example.nutricare.data.remote.AdminAssignDoctorResponse
import com.example.nutricare.data.remote.AdminAuthResponse
import com.example.nutricare.data.remote.AdminLoginRequest
import com.example.nutricare.data.remote.AdminOverviewResponse
import com.example.nutricare.data.remote.AdminPatientResponse
import com.example.nutricare.data.remote.AdminProfileResponse
import com.example.nutricare.data.remote.AdminRejectDoctorRequest
import com.example.nutricare.data.remote.DoctorApprovalResponse
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.SafeLogger
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class AdminRepository(
    private val sessionManager: SessionManager,
    private val apiService: AdminApiService
) {

    suspend fun login(email: String, password: String): Result<AdminAuthResponse> {
        return try {
            val response = apiService.login(
                AdminLoginRequest(
                    email = email.trim(),
                    password = password
                )
            )
            val url = response.raw().request.url.toString()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null && body.adminId.isNotBlank() && body.accessToken.isNotBlank()) {
                    sessionManager.saveSession(body.adminId, body.accessToken, role = "admin")
                    SafeLogger.d("Admin login success | url=$url | status=${response.code()} | reachedServer=true")
                    Result.success(body)
                } else {
                    SafeLogger.e("Admin login empty body | url=$url | status=${response.code()} | reachedServer=true")
                    Result.failure(Exception("Server returned an incomplete admin authentication response."))
                }
            } else {
                Result.failure(mapHttpError(response))
            }
        } catch (e: Exception) {
            Result.failure(mapException(e))
        }
    }

    suspend fun getAdminProfile(): Result<AdminProfileResponse> {
        return executeGet { apiService.getMyProfile() }
    }

    suspend fun getOverview(): Result<AdminOverviewResponse> {
        return executeGet { apiService.getOverview() }
    }

    suspend fun getPendingDoctors(): Result<List<DoctorSummaryResponse>> {
        return executeGet { apiService.getPendingDoctors() }
    }

    suspend fun getApprovedDoctors(): Result<List<DoctorSummaryResponse>> {
        return executeGet { apiService.getApprovedDoctors() }
    }

    suspend fun getDoctorDetails(doctorId: String): Result<DoctorSummaryResponse> {
        return executeGet { apiService.getDoctorDetails(doctorId) }
    }

    suspend fun approveDoctor(doctorId: String): Result<DoctorApprovalResponse> {
        return executeGet { apiService.approveDoctor(doctorId) }
    }

    suspend fun rejectDoctor(doctorId: String, reason: String): Result<DoctorApprovalResponse> {
        return executeGet { apiService.rejectDoctor(doctorId, AdminRejectDoctorRequest(reason.trim())) }
    }

    suspend fun getRegisteredPatients(): Result<List<AdminPatientResponse>> {
        return executeGet { apiService.getRegisteredPatients() }
    }

    suspend fun getRegisteredPatientDetails(patientId: String): Result<AdminPatientResponse> {
        return executeGet { apiService.getRegisteredPatientDetails(patientId) }
    }

    suspend fun assignDoctorToPatient(
        patientId: String,
        doctorId: String
    ): Result<AdminAssignDoctorResponse> {
        return executeGet {
            apiService.assignDoctorToPatient(
                patientId = patientId,
                request = AdminAssignDoctorRequest(doctorId = doctorId)
            )
        }
    }

    suspend fun logout(): Result<Unit> {
        return try {
            if (sessionManager.hasValidSession()) {
                val res = apiService.logout()
                SafeLogger.d("Admin logout | status=${res.code()} | reachedServer=true")
            }
            Result.success(Unit)
        } catch (e: Exception) {
            SafeLogger.e("Admin logout failed; clearing local session", e)
            Result.failure(e)
        } finally {
            sessionManager.clearSession()
        }
    }

    fun hasAdminSession(): Boolean =
        sessionManager.hasValidSession() && sessionManager.getRole() == "admin"

    private suspend fun <T> executeGet(call: suspend () -> Response<T>): Result<T> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty admin response (HTTP ${response.code()})."))
                }
            } else {
                Result.failure(mapHttpError(response))
            }
        } catch (e: Exception) {
            Result.failure(mapException(e))
        }
    }

    private fun mapException(e: Exception): Exception {
        val reachedServer = e is JsonParseException
        SafeLogger.e("Admin API error | reachedServer=$reachedServer", e)
        return when (e) {
            is UnknownServiceException -> Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e)
            is ConnectException -> Exception("Could not connect to FastAPI server (${e.message}).", e)
            is SocketTimeoutException -> Exception("Connection timed out reaching FastAPI server (${e.message}).", e)
            is UnknownHostException -> Exception("Could not resolve server host (${e.message}).", e)
            is JsonParseException -> Exception("Unexpected admin JSON from server (${e.message}).", e)
            is IOException -> Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e)
            else -> e
        }
    }

    private fun mapHttpError(response: Response<*>): ApiException {
        val code = response.code()
        val url = response.raw().request.url.toString()
        SafeLogger.e("Admin HTTP error | url=$url | status=$code | reachedServer=true")
        val message = when (code) {
            401 -> "Invalid admin credentials or expired session."
            403 -> "Access denied: Admin privileges required."
            422 -> "Please enter a valid admin email and password."
            else -> "Admin request failed (HTTP $code)."
        }
        return ApiException(code, message)
    }
}
