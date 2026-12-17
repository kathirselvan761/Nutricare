package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.AiPredictionApiService
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.model.AiStatusResponse
import com.example.nutricare.model.FoodPredictionHistoryResponse
import com.example.nutricare.model.ResearchPredictionRequest
import com.example.nutricare.model.ResearchPredictionResponse

class AiPredictionRepository(
    private val sessionManager: SessionManager,
    private val aiRepository: AiRepository,
    private val predictionApiService: AiPredictionApiService
) {

    fun hasAuthenticatedPatientSession(): Boolean {
        return sessionManager.hasValidSession()
    }

    suspend fun fetchSafetyStatus(): Result<AiStatusResponse> {
        return aiRepository.fetchAiStatus()
    }

    suspend fun fetchFoodPredictionHistory(
        limit: Int = 20,
        offset: Int = 0
    ): Result<FoodPredictionHistoryResponse> {
        if (!sessionManager.hasValidSession()) {
            return Result.failure(IllegalStateException("Authenticated patient session is required."))
        }
        return try {
            val response = predictionApiService.getFoodPredictionHistory(limit = limit, offset = offset)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(
                    ApiException(
                        response.code(),
                        "Unable to load prediction history (HTTP ${response.code()})."
                    )
                )
            }
        } catch (e: Exception) {
            SafeLogger.e("Prediction history fetch error", e)
            Result.failure(e)
        }
    }

    /**
     * Safeguarded research prediction call.
     * Refuses to execute POST /api/ai/research/predict/&lt;model&gt; when patient authentication is missing
     * or when /api/ai/status reports that predictions are disabled.
     */
    suspend fun requestResearchPrediction(
        domain: AiPredictionDomain,
        request: ResearchPredictionRequest
    ): Result<ResearchPredictionResponse> {
        if (!sessionManager.hasValidSession()) {
            return Result.failure(IllegalStateException("Authenticated patient session is required."))
        }

        val statusResult = aiRepository.fetchAiStatus()
        val status = statusResult.getOrElse { err ->
            return Result.failure(err)
        }

        val safety = status.safety
        val researchEnabled = safety?.researchPredictionsEnabled == true
        val patientEnabled = safety?.patientPredictionsEnabled == true
        if (!researchEnabled && !patientEnabled) {
            SafeLogger.d("Blocked prediction POST for ${domain.modelName}: live inference is disabled.")
            return Result.failure(
                IllegalStateException(
                    "Live AI inference is currently disabled (RESEARCH_ONLY / NOT APPROVED)."
                )
            )
        }

        return try {
            val response = when (domain) {
                AiPredictionDomain.FOOD_RECOMMENDATION ->
                    predictionApiService.predictFoodResearch(request)
                AiPredictionDomain.DIETARY_COMPLIANCE ->
                    predictionApiService.predictComplianceResearch(request)
                AiPredictionDomain.HEALTH_TREND ->
                    predictionApiService.predictHealthResearch(request)
            }
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(
                    ApiException(
                        response.code(),
                        "Prediction request rejected (HTTP ${response.code()})."
                    )
                )
            }
        } catch (e: Exception) {
            SafeLogger.e("Prediction request error for ${domain.modelName}", e)
            Result.failure(e)
        }
    }
}
