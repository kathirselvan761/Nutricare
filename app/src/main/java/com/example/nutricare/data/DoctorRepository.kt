package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.AssignedPatientDetailResponse
import com.example.nutricare.data.remote.AssignedPatientResponse
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.DoctorAuthResponse
import com.example.nutricare.data.remote.DoctorLoginRequest
import com.example.nutricare.data.remote.DoctorPatientFoodAnalysisResponse
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.DoctorRegisterResponse
import com.example.nutricare.data.remote.DoctorReviewDecisionCreateRequest
import com.example.nutricare.data.remote.DoctorReviewRequestDto
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.HealthSurveyResponse
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class DoctorRepository(
    private val sessionManager: SessionManager,
    private val apiService: DoctorApiService
) {

    suspend fun registerDoctor(request: DoctorRegisterRequest): Result<DoctorRegisterResponse> {
        return executeCall("Doctor registration") { apiService.registerDoctor(request) }
    }

    suspend fun loginDoctor(email: String, password: String): Result<DoctorAuthResponse> {
        val res = executeCall("Doctor login") {
            apiService.loginDoctor(DoctorLoginRequest(email = email.trim(), password = password))
        }
        if (res.isSuccess) {
            val body = res.getOrThrow()
            sessionManager.saveSession(body.userId, body.accessToken, role = "doctor")
        }
        return res
    }

    suspend fun logoutDoctor(): Result<Unit> {
        return try {
            if (sessionManager.hasValidSession()) {
                val res = apiService.logoutDoctor()
                SafeLogger.d("Doctor logout | status=${res.code()} | reachedServer=true")
            }
            Result.success(Unit)
        } catch (e: Exception) {
            SafeLogger.e("Doctor logout failed; clearing local session", e)
            Result.failure(e)
        } finally {
            sessionManager.clearSession()
        }
    }

    fun hasDoctorSession(): Boolean =
        sessionManager.hasValidSession() && sessionManager.getRole() == "doctor"

    suspend fun getMyProfile(): Result<DoctorSummaryResponse> {
        return executeCall("Doctor profile") { apiService.getMyDoctorProfile() }
    }

    suspend fun getAssignedPatients(): Result<List<AssignedPatientResponse>> {
        return executeCall("Assigned patients") { apiService.getAssignedPatients() }
    }

    suspend fun getPatientDetails(patientId: String): Result<AssignedPatientDetailResponse> {
        return executeCall("Patient details") { apiService.getAssignedPatientDetails(patientId) }
    }

    suspend fun getPatientHealthSurvey(patientId: String): Result<HealthSurveyResponse> {
        return executeCall("Patient health survey") { apiService.getAssignedPatientHealthSurvey(patientId) }
    }

    suspend fun getPatientDietSurvey(patientId: String): Result<DietSurveyResponse> {
        return executeCall("Patient diet survey") { apiService.getAssignedPatientDietSurvey(patientId) }
    }

    suspend fun getPatientFoodAnalysis(patientId: String): Result<DoctorPatientFoodAnalysisResponse> {
        return executeCall("Patient food analysis") { apiService.getAssignedPatientFoodAnalysis(patientId) }
    }

    suspend fun generatePatientRecommendation(patientId: String): Result<com.example.nutricare.data.remote.DoctorGenerateRecommendationResponse> {
        return executeCall("Generate food recommendation") { apiService.generatePatientRecommendation(patientId) }
    }

    suspend fun listDoctorReviews(): Result<List<DoctorReviewRequestDto>> {
        return executeCall("Doctor review queue") { apiService.listDoctorReviews() }
    }

    suspend fun listDoctorReviewHistory(): Result<List<DoctorReviewRequestDto>> {
        return executeCall("Doctor review history") { apiService.listDoctorReviewHistory() }
    }

    suspend fun submitReviewDecision(
        reviewId: String,
        decision: String,
        clinicalNotes: String,
        modifications: List<String> = emptyList()
    ): Result<DoctorReviewRequestDto> {
        return executeCall("Submit review decision") {
            apiService.submitReviewDecision(
                reviewId = reviewId,
                request = DoctorReviewDecisionCreateRequest(
                    decision = decision,
                    clinicalNotes = clinicalNotes,
                    requestedModifications = modifications
                )
            )
        }
    }

    private suspend fun <T> executeCall(
        label: String,
        call: suspend () -> Response<T>
    ): Result<T> {
        return try {
            val response = call()
            val url = response.raw().request.url.toString()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    SafeLogger.d("$label success | url=$url | status=${response.code()} | reachedServer=true")
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty response (HTTP ${response.code()})."))
                }
            } else {
                val code = response.code()
                SafeLogger.e("$label HTTP error | url=$url | status=$code | reachedServer=true")
                val rawBody = try {
                    response.errorBody()?.string()
                } catch (_: Exception) {
                    null
                }
                val serverDetail = try {
                    if (!rawBody.isNullOrBlank()) {
                        val obj = com.google.gson.JsonParser.parseString(rawBody).asJsonObject
                        val d = obj.get("detail")
                        if (d != null && !d.isJsonNull && d.isJsonPrimitive) d.asString else null
                    } else null
                } catch (_: Exception) {
                    null
                }
                val msg = when (code) {
                    401 -> serverDetail ?: "Invalid credentials or expired doctor session."
                    403 -> serverDetail ?: "Access denied: Approved doctor privileges or patient assignment required."
                    404 -> serverDetail ?: "Requested record was not found."
                    409 -> serverDetail ?: "Email or medical license number is already registered."
                    422 -> serverDetail ?: "Please check your input details."
                    else -> serverDetail ?: "$label failed (HTTP $code)."
                }
                Result.failure(ApiException(code, msg))
            }
        } catch (e: UnknownServiceException) {
            SafeLogger.e("$label cleartext blocked | reachedServer=false", e)
            Result.failure(Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e))
        } catch (e: ConnectException) {
            SafeLogger.e("$label connection refused | reachedServer=false", e)
            Result.failure(Exception("Could not connect to FastAPI server (${e.message}).", e))
        } catch (e: SocketTimeoutException) {
            SafeLogger.e("$label timeout | reachedServer=false", e)
            Result.failure(Exception("Connection timed out reaching FastAPI server (${e.message}).", e))
        } catch (e: UnknownHostException) {
            SafeLogger.e("$label unknown host | reachedServer=false", e)
            Result.failure(Exception("Could not resolve server host (${e.message}).", e))
        } catch (e: JsonParseException) {
            SafeLogger.e("$label JSON parse error | reachedServer=true", e)
            Result.failure(Exception("Unexpected response format (${e.message}).", e))
        } catch (e: IOException) {
            SafeLogger.e("$label I/O error | reachedServer=false", e)
            Result.failure(Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e))
        } catch (e: Exception) {
            SafeLogger.e("$label unexpected error", e)
            Result.failure(e)
        }
    }
}
