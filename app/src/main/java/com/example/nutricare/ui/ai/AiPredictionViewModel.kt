package com.example.nutricare.ui.ai

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AiPredictionRepository
import com.example.nutricare.model.AiPredictionDomain
import com.example.nutricare.model.AiPredictionUiState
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
}
