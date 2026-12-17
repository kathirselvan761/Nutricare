package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.AssignedPatientDetailResponse
import com.example.nutricare.data.remote.AssignedPatientResponse
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.DoctorAuthResponse
import com.example.nutricare.data.remote.DoctorLoginRequest
import com.example.nutricare.data.remote.DoctorRecommendationCreateRequest
import com.example.nutricare.data.remote.DoctorRecommendationResponse
import com.example.nutricare.data.remote.DoctorRecommendationUpdateRequest
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.DoctorRegisterResponse
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.NutritionalAnalysisResponse
import com.example.nutricare.data.remote.PatientFoodLogResponse
import com.example.nutricare.data.remote.PatientPreferenceResponse
import com.example.nutricare.data.remote.PatientQuarterlyHealthSnapshotResponse
import com.example.nutricare.data.remote.PatientWeeklyComplianceResponse
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.FoodCatalogResponse
import com.example.nutricare.model.FoodPredictionHistoryResponse
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.SyntheticFoodPredictionRequest
import com.example.nutricare.model.SyntheticFoodPredictionResponse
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

    suspend fun getPatientPreferences(patientId: String): Result<PatientPreferenceResponse> {
        return executeCall("Patient preferences") { apiService.getAssignedPatientPreferences(patientId) }
    }

    suspend fun getPatientFoodLogs(patientId: String): Result<List<PatientFoodLogResponse>> {
        return executeCall("Patient food logs") { apiService.getAssignedPatientFoodLogs(patientId) }
    }

    suspend fun getPatientComplianceHistory(patientId: String): Result<List<PatientWeeklyComplianceResponse>> {
        return executeCall("Patient compliance history") {
            apiService.getAssignedPatientComplianceHistory(patientId)
        }
    }

    suspend fun getPatientHealthSnapshots(patientId: String): Result<List<PatientQuarterlyHealthSnapshotResponse>> {
        return executeCall("Patient health snapshots") {
            apiService.getAssignedPatientHealthSnapshots(patientId)
        }
    }

    suspend fun getPatientFoodResearchPredictions(
        patientId: String,
        limit: Int = 20,
        offset: Int = 0
    ): Result<FoodPredictionHistoryResponse> {
        return executeCall("Patient AI research predictions") {
            apiService.getAssignedPatientFoodResearchPredictions(patientId, limit, offset)
        }
    }

    suspend fun getSyntheticFoodCatalog(): Result<FoodCatalogResponse> {
        return executeCall("Synthetic food research catalog") {
            apiService.getSyntheticFoodCatalog()
        }
    }

    suspend fun runSyntheticFoodPrediction(
        patientId: String,
        dishName: String,
        cuisineType: String,
        syntheticProfileId: String = "default_research_profile"
    ): Result<SyntheticFoodPredictionResponse> {
        return executeCall("Synthetic food research prediction") {
            apiService.runSyntheticFoodPrediction(
                SyntheticFoodPredictionRequest(
                    patientId = patientId,
                    syntheticData = true,
                    dishName = dishName,
                    cuisineType = cuisineType,
                    syntheticProfileId = syntheticProfileId
                )
            )
        }
    }

    suspend fun listPatientRecommendations(
        patientId: String
    ): Result<List<DoctorRecommendationResponse>> {
        return executeCall("Doctor recommendations") {
            apiService.listPatientRecommendations(patientId)
        }
    }

    suspend fun getPatientRecommendation(
        patientId: String,
        recommendationId: String
    ): Result<DoctorRecommendationResponse> {
        return executeCall("Doctor recommendation details") {
            apiService.getPatientRecommendation(patientId, recommendationId)
        }
    }

    suspend fun createPatientRecommendation(
        patientId: String,
        request: DoctorRecommendationCreateRequest
    ): Result<DoctorRecommendationResponse> {
        return executeCall("Create recommendation") {
            apiService.createPatientRecommendation(patientId, request)
        }
    }

    suspend fun updatePatientRecommendation(
        patientId: String,
        recommendationId: String,
        request: DoctorRecommendationUpdateRequest
    ): Result<DoctorRecommendationResponse> {
        return executeCall("Update recommendation") {
            apiService.updatePatientRecommendation(patientId, recommendationId, request)
        }
    }

    suspend fun submitPatientRecommendation(
        patientId: String,
        recommendationId: String
    ): Result<DoctorRecommendationResponse> {
        return executeCall("Submit recommendation") {
            apiService.submitPatientRecommendation(patientId, recommendationId)
        }
    }

    suspend fun runPatientNutritionalAnalysis(
        patientId: String
    ): Result<NutritionalAnalysisResponse> {
        return executeCall("Run nutritional analysis") {
            apiService.runPatientNutritionalAnalysis(patientId)
        }
    }

    suspend fun getPatientNutritionalAnalysis(
        patientId: String
    ): Result<NutritionalAnalysisResponse> {
        return executeCall("Nutritional analysis") {
            apiService.getPatientNutritionalAnalysis(patientId)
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
                val msg = when (code) {
                    401 -> "Invalid credentials or expired doctor session."
                    403 -> "Access denied: Approved doctor privileges or patient assignment required."
                    404 -> "Requested record was not found."
                    409 -> "Email or medical license number is already registered."
                    422 -> "Please check your input details."
                    else -> "$label failed (HTTP $code)."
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
