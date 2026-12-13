package com.example.nutricare.model

import com.google.gson.annotations.SerializedName

data class AiServerStatus(
    @SerializedName("status") val status: String? = null,
    @SerializedName("project") val project: String? = null,
    @SerializedName("total_models") val totalModels: Int? = null,
    @SerializedName("loaded_models") val loadedModels: Int? = null,
    @SerializedName("failed_models") val failedModels: Int? = null,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean? = null,
    @SerializedName("timestamp") val timestamp: String? = null,
    @SerializedName("available") val available: Boolean = false,
    @SerializedName("error") val error: String? = null,
    @SerializedName("http_status") val httpStatus: Int? = null
)

data class AiModelInfo(
    @SerializedName("status") val status: String? = null,
    @SerializedName("algorithm") val algorithm: String? = null,
    @SerializedName("task") val task: String? = null,
    @SerializedName("feature_count") val featureCount: Int? = null,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean? = null
)

data class AiModelsMetadata(
    @SerializedName("available") val available: Boolean = false,
    @SerializedName("total_models") val totalModels: Int? = null,
    @SerializedName("loaded_models") val loadedModels: Int? = null,
    @SerializedName("total_input_features") val totalInputFeatures: Int? = null,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean? = null,
    @SerializedName("error") val error: String? = null
)

data class AiSafetyStatus(
    @SerializedName("project") val project: String? = null,
    @SerializedName("mode") val mode: String? = null,
    @SerializedName("clinical_deployment") val clinicalDeployment: String? = null,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean? = null,
    @SerializedName("patient_predictions_enabled") val patientPredictionsEnabled: Boolean? = null,
    @SerializedName("patient_consumption_allowed") val patientConsumptionAllowed: Boolean? = null,
    @SerializedName("research_predictions_enabled") val researchPredictionsEnabled: Boolean? = null,
    @SerializedName("research_authentication_required") val researchAuthenticationRequired: Boolean? = null,
    @SerializedName("nutrition_verification") val nutritionVerification: String? = null,
    @SerializedName("allergen_verification") val allergenVerification: String? = null,
    @SerializedName("doctor_approval") val doctorApproval: String? = null,
    @SerializedName("clinical_validation") val clinicalValidation: String? = null,
    @SerializedName("fresh_independent_holdout") val freshIndependentHoldout: String? = null,
    @SerializedName("message") val message: String? = null,
    @SerializedName("available") val available: Boolean = false,
    @SerializedName("error") val error: String? = null,
    @SerializedName("http_status") val httpStatus: Int? = null
)

data class AiStatusResponse(
    @SerializedName("ai_server") val aiServer: AiServerStatus? = null,
    @SerializedName("models") val models: Map<String, AiModelInfo>? = null,
    @SerializedName("models_metadata") val modelsMetadata: AiModelsMetadata? = null,
    @SerializedName("safety") val safety: AiSafetyStatus? = null,
    @SerializedName("overall_status") val overallStatus: String? = null
)
