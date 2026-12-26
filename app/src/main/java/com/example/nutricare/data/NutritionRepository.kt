package com.example.nutricare.data

import com.example.nutricare.data.remote.DietaryMonitoringCreateRequest
import com.example.nutricare.data.remote.DietaryMonitoringDto
import com.example.nutricare.data.remote.DiseaseExplanationDto
import com.example.nutricare.data.remote.DoctorReviewRequestDto
import com.example.nutricare.data.remote.EducationalMealPlanDto
import com.example.nutricare.data.remote.ExplainDiseaseRequestDto
import com.example.nutricare.data.remote.FoodAlternativesRequestDto
import com.example.nutricare.data.remote.FoodAlternativesResultDto
import com.example.nutricare.data.remote.FoodAnalysisRecordDto
import com.example.nutricare.data.remote.FoodLogCreateRequest
import com.example.nutricare.data.remote.FoodLogResponseDto
import com.example.nutricare.data.remote.MLStatusDto
import com.example.nutricare.data.remote.MLSyntheticCombinedRequestDto
import com.example.nutricare.data.remote.MLSyntheticCombinedResultDto
import com.example.nutricare.data.remote.NotificationCreateRequest
import com.example.nutricare.data.remote.NotificationDto
import com.example.nutricare.data.remote.NotificationPreferenceDto
import com.example.nutricare.data.remote.NotificationPreferenceUpdateRequest
import com.example.nutricare.data.remote.NutritionApiService
import com.example.nutricare.data.remote.PatientCompleteAnalysisRequest
import com.example.nutricare.data.remote.PatientCompleteAnalysisResultDto
import com.example.nutricare.data.remote.SafeLogger
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class NutritionRepository(
    private val apiService: NutritionApiService
) {
    suspend fun createFoodLog(request: FoodLogCreateRequest): Result<FoodLogResponseDto> =
        execute("Create food log") { apiService.createFoodLog(request) }

    suspend fun listFoodLogs(): Result<List<FoodLogResponseDto>> =
        execute("List food logs") { apiService.listFoodLogs() }

    suspend fun runCompleteAnalysis(
        query: String,
        planScope: String = "daily",
        language: String = "auto"
    ): Result<PatientCompleteAnalysisResultDto> =
        execute("Complete nutrition analysis") {
            apiService.runCompleteAnalysis(
                PatientCompleteAnalysisRequest(
                    query = query,
                    planScope = planScope,
                    language = language,
                    submitForDoctorReview = true
                )
            )
        }

    suspend fun listAnalyses(): Result<List<FoodAnalysisRecordDto>> =
        execute("List food analyses") { apiService.listFoodAnalyses() }

    suspend fun listMealPlans(): Result<List<EducationalMealPlanDto>> =
        execute("List meal plans") { apiService.listMealPlans() }

    suspend fun listPatientReviews(): Result<List<DoctorReviewRequestDto>> =
        execute("List patient reviews") { apiService.listPatientReviews() }

    suspend fun saveDailyMonitoring(request: DietaryMonitoringCreateRequest): Result<DietaryMonitoringDto> =
        execute("Save daily monitoring") { apiService.upsertDailyMonitoring(request) }

    suspend fun listDailyMonitoring(): Result<List<DietaryMonitoringDto>> =
        execute("List daily monitoring") { apiService.listDailyMonitoring() }

    suspend fun listNotifications(): Result<List<NotificationDto>> =
        execute("List notifications") { apiService.listNotifications() }

    suspend fun createNotification(request: NotificationCreateRequest): Result<NotificationDto> =
        execute("Create notification") { apiService.createNotification(request) }

    suspend fun markNotificationRead(notificationId: String): Result<NotificationDto> =
        execute("Mark notification read") { apiService.markNotificationRead(notificationId) }

    suspend fun cancelNotification(notificationId: String): Result<NotificationDto> =
        execute("Cancel notification") { apiService.cancelNotification(notificationId) }

    suspend fun getPreferences(): Result<NotificationPreferenceDto> =
        execute("Get notification preferences") { apiService.getNotificationPreferences() }

    suspend fun updatePreferences(request: NotificationPreferenceUpdateRequest): Result<NotificationPreferenceDto> =
        execute("Update notification preferences") { apiService.updateNotificationPreferences(request) }

    suspend fun explainDisease(disease: String, language: String = "english"): Result<DiseaseExplanationDto> =
        execute("Explain disease") {
            apiService.explainDisease(ExplainDiseaseRequestDto(disease = disease, language = language))
        }

    suspend fun getFoodAlternatives(foodName: String): Result<FoodAlternativesResultDto> =
        execute("Food alternatives") {
            apiService.getFoodAlternatives(FoodAlternativesRequestDto(foodName = foodName))
        }

    suspend fun getMlStatus(): Result<MLStatusDto> =
        execute("ML status") { apiService.getMlStatus() }

    suspend fun predictAllSyntheticResearch(request: MLSyntheticCombinedRequestDto): Result<MLSyntheticCombinedResultDto> =
        execute("ML research diagnostic prediction") { apiService.predictAllSynthetic(request) }

    private suspend fun <T> execute(
        label: String,
        call: suspend () -> Response<T>
    ): Result<T> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    Result.success(body)
                } else {
                    Result.failure(Exception("$label returned empty body (HTTP ${response.code()})."))
                }
            } else {
                val code = response.code()
                SafeLogger.e("$label HTTP error status=$code")
                val serverDetail = try {
                    val raw = response.errorBody()?.string()
                    if (!raw.isNullOrBlank()) {
                        com.google.gson.JsonParser.parseString(raw).asJsonObject
                            .get("detail")
                            ?.takeIf { it.isJsonPrimitive }
                            ?.asString
                    } else null
                } catch (_: Exception) {
                    null
                }
                val msg = when (code) {
                    400 -> serverDetail ?: "Complete required health/diet info or log foods before running analysis."
                    401 -> serverDetail ?: "Session expired. Please sign in again."
                    403 -> serverDetail ?: "Research access is currently unavailable for this resource."
                    409 -> serverDetail ?: "Notification category disabled or duplicate action submitted."
                    422 -> serverDetail ?: "Invalid input or disallowed medication schedule text."
                    502, 503, 504 -> serverDetail ?: "ML or AI Recommendation service is temporarily unavailable."
                    else -> serverDetail ?: "$label failed (HTTP $code)."
                }
                Result.failure(ApiException(code, msg))
            }
        } catch (e: ConnectException) {
            Result.failure(Exception("Cannot reach backend server (${e.message}).", e))
        } catch (e: SocketTimeoutException) {
            Result.failure(Exception("Backend request timed out (${e.message}).", e))
        } catch (e: UnknownHostException) {
            Result.failure(Exception("Server host could not be resolved (${e.message}).", e))
        } catch (e: JsonParseException) {
            Result.failure(Exception("Unexpected JSON response (${e.message}).", e))
        } catch (e: IOException) {
            Result.failure(Exception("Network I/O failure (${e.message}).", e))
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}
