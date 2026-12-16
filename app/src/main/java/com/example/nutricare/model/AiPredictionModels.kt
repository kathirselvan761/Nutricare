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
        description = "Research-only synthetic food ordering prediction (LightGBM, 28 features). Class 0 = Not ordered, Class 1 = Ordered. Predicts ordering behaviour, NOT nutritional suitability."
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

data class FoodPredictionResult(
    @SerializedName("prediction")
    val prediction: Int? = null,
    @SerializedName("predicted_label")
    val predictedLabel: String? = null,
    @SerializedName("order_probability")
    val orderProbability: Double? = null,
    @SerializedName("class_probabilities")
    val classProbabilities: Map<String, Double>? = null,
    @SerializedName("interpretation")
    val interpretation: String = "Synthetic food ordering prediction. Not nutritional suitability.",
    @SerializedName("clinical_use_allowed")
    val clinicalUseAllowed: Boolean = false,
    @SerializedName("patient_consumption_allowed")
    val patientConsumptionAllowed: Boolean = false
)

/**
 * Matches FastAPI ResearchPredictionResponse envelope in app/schemas/ai_prediction.py.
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
    @SerializedName("parsed_food_result")
    val parsedFoodResult: FoodPredictionResult? = null,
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
