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

data class FoodPredictionHistoryItem(
    @SerializedName("prediction_id")
    val predictionId: String = "",
    @SerializedName("model_name")
    val modelName: String = "food_recommendation",
    @SerializedName("prediction_status")
    val predictionStatus: String = "",
    @SerializedName("dish_name")
    val dishName: String? = null,
    @SerializedName("cuisine_type")
    val cuisineType: String? = null,
    @SerializedName("predicted_class")
    val predictedClass: Int? = null,
    @SerializedName("predicted_label")
    val predictedLabel: String? = null,
    @SerializedName("prediction_probability")
    val predictionProbability: Double? = null,
    @SerializedName("interpretation")
    val interpretation: String = "Synthetic food ordering prediction. Not nutritional suitability.",
    @SerializedName("research_only")
    val researchOnly: Boolean = true,
    @SerializedName("clinical_use_allowed")
    val clinicalUseAllowed: Boolean = false,
    @SerializedName("created_at")
    val createdAt: String? = null
)

data class FoodPredictionHistoryResponse(
    @SerializedName("items")
    val items: List<FoodPredictionHistoryItem> = emptyList(),
    @SerializedName("total")
    val total: Int = 0,
    @SerializedName("limit")
    val limit: Int = 20,
    @SerializedName("offset")
    val offset: Int = 0,
    @SerializedName("has_more")
    val hasMore: Boolean = false,
    @SerializedName("research_only")
    val researchOnly: Boolean = true,
    @SerializedName("safety_notice")
    val safetyNotice: String = "RESEARCH_ONLY: Predictions reflect synthetic ordering behaviour, not nutritional suitability or medical advice."
)

data class AiPredictionUiState(
    val selectedDomain: AiPredictionDomain = AiPredictionDomain.FOOD_RECOMMENDATION,
    val isLoading: Boolean = false,
    val isInferenceEnabled: Boolean = false,
    val isMockResult: Boolean = false,
    val safetyStatus: AiStatusResponse? = null,
    val predictionResponse: ResearchPredictionResponse? = null,
    val infoMessage: String? = null,
    val errorMessage: String? = null,
    val isHistoryLoading: Boolean = false,
    val isLoadingMoreHistory: Boolean = false,
    val historyItems: List<FoodPredictionHistoryItem> = emptyList(),
    val historyTotal: Int = 0,
    val hasMoreHistory: Boolean = false,
    @SerializedName("historyErrorMessage")
    val historyErrorMessage: String? = null
)

data class SyntheticProfileOption(
    @SerializedName("id")
    val id: String = "",
    @SerializedName("label")
    val label: String = ""
)

data class FoodCatalogResponse(
    @SerializedName("dish_names")
    val dishNames: List<String> = emptyList(),
    @SerializedName("cuisine_types")
    val cuisineTypes: List<String> = emptyList(),
    @SerializedName("synthetic_profiles")
    val syntheticProfiles: List<SyntheticProfileOption> = emptyList(),
    @SerializedName("research_only")
    val researchOnly: Boolean = true
)

data class SyntheticFoodPredictionRequest(
    @SerializedName("patient_id")
    val patientId: String? = null,
    @SerializedName("synthetic_data")
    val syntheticData: Boolean = true,
    @SerializedName("dish_name")
    val dishName: String,
    @SerializedName("cuisine_type")
    val cuisineType: String,
    @SerializedName("synthetic_profile_id")
    val syntheticProfileId: String = "default_research_profile"
)

data class SyntheticFoodPredictionResponse(
    @SerializedName("prediction_id")
    val predictionId: String = "",
    @SerializedName("patient_id")
    val patientId: String = "",
    @SerializedName("model_name")
    val modelName: String = "food_recommendation",
    @SerializedName("model_version")
    val modelVersion: String = "optimized_lightgbm",
    @SerializedName("dish_name")
    val dishName: String = "",
    @SerializedName("cuisine_type")
    val cuisineType: String = "",
    @SerializedName("predicted_class")
    val predictedClass: Int = 0,
    @SerializedName("predicted_label")
    val predictedLabel: String = "",
    @SerializedName("class_probabilities")
    val classProbabilities: Map<String, Double> = emptyMap(),
    @SerializedName("prediction_probability")
    val predictionProbability: Double = 0.0,
    @SerializedName("interpretation")
    val interpretation: String = "",
    @SerializedName("synthetic_data")
    val syntheticData: Boolean = true,
    @SerializedName("research_only")
    val researchOnly: Boolean = true,
    @SerializedName("clinical_use_allowed")
    val clinicalUseAllowed: Boolean = false,
    @SerializedName("patient_consumption_allowed")
    val patientConsumptionAllowed: Boolean = false,
    @SerializedName("prediction_status")
    val predictionStatus: String = "success",
    @SerializedName("execution_time")
    val executionTime: Double = 0.0,
    @SerializedName("created_at")
    val createdAt: String? = null,
    @SerializedName("safety_notice")
    val safetyNotice: String = ""
)
