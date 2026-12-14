package com.example.nutricare.model

import com.google.gson.annotations.SerializedName

enum class AiPredictionDomain(
    val title: String,
    val modelName: String,
    val featureCount: Int,
    val description: String
) {
    FOOD_RECOMMENDATION(
        title = "Food Recommendation",
        modelName = "food_recommendation",
        featureCount = 28,
        description = "Research-only meal suitability preview (LightGBM, 28 features). Pending output schema & class-label verification."
    ),
    DIETARY_COMPLIANCE(
        title = "Dietary Compliance",
        modelName = "dietary_compliance",
        featureCount = 8,
        description = "Research-only weekly adherence preview (LightGBM, 8 features). Pending weekly history & scale verification."
    ),
    HEALTH_TREND(
        title = "Health Trend",
        modelName = "health_trend",
        featureCount = 14,
        description = "Research-only quarterly trend preview (XGBoost, 14 features). Pending quarterly history & leakage resolution."
    )
}

/**
 * Matches FastAPI ResearchPredictionRequest in app/schemas/ai_prediction.py.
 */
data class ResearchPredictionRequest(
    @SerializedName("patient_id")
    val patientId: String? = null,
    @SerializedName("synthetic_data")
    val syntheticData: Boolean = true,
    @SerializedName("override_features")
    val overrideFeatures: Map<String, Any?>? = null
)

/**
 * Matches FastAPI ResearchPredictionResponse envelope in app/schemas/ai_prediction.py.
 * Note: Inner keys of [predictionResult] are PENDING until the ML team supplies
 * verified 200 response contracts and class-label mappings.
 */
data class ResearchPredictionResponse(
    @SerializedName("patient_id")
    val patientId: String = "",
    @SerializedName("model_name")
    val modelName: String = "",
    @SerializedName("research_only")
    val researchOnly: Boolean = true,
    @SerializedName("prediction_status")
    val predictionStatus: String = "",
    @SerializedName("execution_time")
    val executionTime: Double = 0.0,
    @SerializedName("prediction_result")
    val predictionResult: Map<String, Any?> = emptyMap(),
    @SerializedName("safety_notice")
    val safetyNotice: String = "RESEARCH_ONLY: Not approved for clinical use."
)

data class AiPredictionUiState(
    val selectedDomain: AiPredictionDomain = AiPredictionDomain.FOOD_RECOMMENDATION,
    val isLoading: Boolean = false,
    val isInferenceEnabled: Boolean = false,
    val safetyStatus: AiStatusResponse? = null,
    val predictionResponse: ResearchPredictionResponse? = null,
    val infoMessage: String? = null,
    val errorMessage: String? = null
)
