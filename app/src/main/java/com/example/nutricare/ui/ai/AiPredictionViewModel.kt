package com.example.nutricare.ui.ai

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AiPredictionRepository
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.model.AiPredictionUiState
import com.example.nutricare.model.FoodPredictionResult
import com.example.nutricare.model.ResearchPredictionResponse
import kotlinx.coroutines.launch

class AiPredictionViewModel : ViewModel() {

    private var repository: AiPredictionRepository? = null

    var uiState by mutableStateOf(AiPredictionUiState())
        private set

    fun configureRepository(aiPredictionRepository: AiPredictionRepository) {
        if (repository == null) {
            repository = aiPredictionRepository
        }
    }

    fun selectDomain(domain: AiPredictionDomain) {
        uiState = uiState.copy(
            selectedDomain = domain,
            isMockResult = false,
            predictionResponse = null,
            errorMessage = null,
            infoMessage = null
        )
    }

    fun loadSafetyStatus(domain: AiPredictionDomain = uiState.selectedDomain) {
        val repo = repository ?: return
        uiState = uiState.copy(
            selectedDomain = domain,
            isLoading = true,
            errorMessage = null,
            infoMessage = null
        )
        viewModelScope.launch {
            val result = repo.fetchSafetyStatus()
            result.fold(
                onSuccess = { status ->
                    val safety = status.safety
                    val enabled = safety?.researchPredictionsEnabled == true &&
                        safety.patientPredictionsEnabled == true
                    uiState = uiState.copy(
                        isLoading = false,
                        isInferenceEnabled = enabled,
                        safetyStatus = status,
                        infoMessage = if (!enabled) {
                            "Live inference is currently disabled (RESEARCH_ONLY). Output contract pending ML team confirmation."
                        } else {
                            null
                        }
                    )
                },
                onFailure = { error ->
                    uiState = uiState.copy(
                        isLoading = false,
                        isInferenceEnabled = false,
                        errorMessage = error.message ?: "Unable to verify AI safety status."
                    )
                }
            )
        }
    }

    fun attemptPreviewInference(domain: AiPredictionDomain = uiState.selectedDomain) {
        if (!uiState.isInferenceEnabled) {
            uiState = uiState.copy(
                selectedDomain = domain,
                infoMessage = "Prediction blocked: live AI inference is currently disabled (RESEARCH_ONLY / NOT APPROVED)."
            )
            return
        }
        uiState = uiState.copy(
            selectedDomain = domain,
            infoMessage = "Synthetic-only research contract is awaiting ML team response schema verification."
        )
    }

    /**
     * Safe local mock preview for Food Recommendation UI testing only.
     * Never calls external prediction endpoints and never persists to backend.
     */
    fun previewMockFoodResult(predictedClass: Int) {
        val clampedClass = if (predictedClass == 1) 1 else 0
        val label = if (clampedClass == 1) "ordered" else "not_ordered"
        val prob1 = if (clampedClass == 1) 0.82 else 0.14
        val mockResponse = ResearchPredictionResponse(
            patientId = "mock-patient",
            modelName = AiPredictionDomain.FOOD_RECOMMENDATION.modelName,
            researchOnly = true,
            predictionStatus = "MOCK_PREVIEW",
            executionTime = 0.0,
            predictionResult = mapOf(
                "status" to "MOCK_DATA",
                "prediction" to clampedClass,
                "class_probabilities" to mapOf("0" to (1.0 - prob1), "1" to prob1)
            ),
            parsedFoodResult = FoodPredictionResult(
                prediction = clampedClass,
                predictedLabel = label,
                orderProbability = prob1,
                classProbabilities = mapOf("0" to (1.0 - prob1), "1" to prob1),
                interpretation = "MOCK DATA: Predicted ordering behaviour only, NOT nutritional suitability or a medical recommendation.",
                clinicalUseAllowed = false,
                patientConsumptionAllowed = false
            ),
            safetyNotice = "MOCK DATA • RESEARCH ONLY • NOT A MEDICAL RECOMMENDATION"
        )
        uiState = uiState.copy(
            selectedDomain = AiPredictionDomain.FOOD_RECOMMENDATION,
            isMockResult = true,
            predictionResponse = mockResponse,
            errorMessage = null,
            infoMessage = "Showing local MOCK DATA for UI testing only."
        )
    }

    fun loadFoodPredictionHistory(limit: Int = 20) {
        val repo = repository ?: return
        uiState = uiState.copy(
            isHistoryLoading = true,
            historyErrorMessage = null
        )
        viewModelScope.launch {
            val result = repo.fetchFoodPredictionHistory(limit = limit, offset = 0)
            result.fold(
                onSuccess = { response ->
                    uiState = uiState.copy(
                        isHistoryLoading = false,
                        historyItems = response.items,
                        historyTotal = response.total,
                        hasMoreHistory = response.hasMore,
                        historyErrorMessage = null
                    )
                },
                onFailure = { error ->
                    uiState = uiState.copy(
                        isHistoryLoading = false,
                        historyErrorMessage = error.message ?: "Unable to load prediction history."
                    )
                }
            )
        }
    }

    fun loadMoreFoodPredictionHistory(limit: Int = 20) {
        val repo = repository ?: return
        if (uiState.isLoadingMoreHistory || !uiState.hasMoreHistory) return
        val nextOffset = uiState.historyItems.size
        uiState = uiState.copy(isLoadingMoreHistory = true, historyErrorMessage = null)
        viewModelScope.launch {
            val result = repo.fetchFoodPredictionHistory(limit = limit, offset = nextOffset)
            result.fold(
                onSuccess = { response ->
                    uiState = uiState.copy(
                        isLoadingMoreHistory = false,
                        historyItems = uiState.historyItems + response.items,
                        historyTotal = response.total,
                        hasMoreHistory = response.hasMore,
                        historyErrorMessage = null
                    )
                },
                onFailure = { error ->
                    uiState = uiState.copy(
                        isLoadingMoreHistory = false,
                        historyErrorMessage = error.message ?: "Unable to load more prediction history."
                    )
                }
            )
        }
    }
}
