package com.example.nutricare.model

import com.google.gson.annotations.SerializedName

data class HealthSurvey(
    val id: String = "",
    val patientId: String = "",
    val age: Int = 0,
    val gender: String = "",
    val heightCm: Double = 0.0,
    val weightKg: Double = 0.0,
    val waistCm: Double? = null,
    val diagnosedDiseases: List<String> = emptyList(),
    val diseaseDuration: String = "",
    val currentMedications: String = "",
    val familyMedicalHistory: String = "",
    val physicalActivityLevel: String = "",
    val smokingStatus: String = "",
    val submittedAt: Long = System.currentTimeMillis()
) {
    fun toMap(): Map<String, Any?> {
        return mapOf(
            "id" to id,
            "patientId" to patientId,
            "age" to age,
            "gender" to gender,
            "heightCm" to heightCm,
            "weightKg" to weightKg,
            "waistCm" to waistCm,
            "diagnosedDiseases" to diagnosedDiseases,
            "diseaseDuration" to diseaseDuration,
            "currentMedications" to currentMedications,
            "familyMedicalHistory" to familyMedicalHistory,
            "physicalActivityLevel" to physicalActivityLevel,
            "smokingStatus" to smokingStatus,
            "submittedAt" to submittedAt
        )
    }
}

/**
 * POST /api/health-surveys/ request body.
 * patient_id is omitted because FastAPI derives it from the Bearer token.
 */
data class HealthSurveyCreateRequest(
    @SerializedName("age") val age: Int? = null,
    @SerializedName("gender") val gender: String? = null,
    @SerializedName("height_cm") val heightCm: Double? = null,
    @SerializedName("weight_kg") val weightKg: Double? = null,
    @SerializedName("waist_cm") val waistCm: Double? = null,
    @SerializedName("diagnosed_conditions") val diagnosedConditions: List<String> = emptyList(),
    @SerializedName("other_conditions") val otherConditions: String? = null,
    @SerializedName("disease_duration") val diseaseDuration: String? = null,
    @SerializedName("medications") val medications: List<String> = emptyList(),
    @SerializedName("family_history") val familyHistory: String? = null,
    @SerializedName("activity_level") val activityLevel: String? = null,
    @SerializedName("smoking_status") val smokingStatus: String? = null
)

/**
 * PUT /api/health-surveys/{patient_id} request body.
 * Supports partial updates: null fields are omitted by Gson by default.
 */
data class HealthSurveyUpdateRequest(
    @SerializedName("age") val age: Int? = null,
    @SerializedName("gender") val gender: String? = null,
    @SerializedName("height_cm") val heightCm: Double? = null,
    @SerializedName("weight_kg") val weightKg: Double? = null,
    @SerializedName("waist_cm") val waistCm: Double? = null,
    @SerializedName("diagnosed_conditions") val diagnosedConditions: List<String>? = null,
    @SerializedName("other_conditions") val otherConditions: String? = null,
    @SerializedName("disease_duration") val diseaseDuration: String? = null,
    @SerializedName("medications") val medications: List<String>? = null,
    @SerializedName("family_history") val familyHistory: String? = null,
    @SerializedName("activity_level") val activityLevel: String? = null,
    @SerializedName("smoking_status") val smokingStatus: String? = null
)

data class HealthSurveyResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("age") val age: Int? = null,
    @SerializedName("gender") val gender: String? = null,
    @SerializedName("height_cm") val heightCm: Double? = null,
    @SerializedName("weight_kg") val weightKg: Double? = null,
    @SerializedName("waist_cm") val waistCm: Double? = null,
    @SerializedName("diagnosed_conditions") val diagnosedConditions: List<String> = emptyList(),
    @SerializedName("other_conditions") val otherConditions: String? = null,
    @SerializedName("disease_duration") val diseaseDuration: String? = null,
    @SerializedName("medications") val medications: List<String> = emptyList(),
    @SerializedName("family_history") val familyHistory: String? = null,
    @SerializedName("activity_level") val activityLevel: String? = null,
    @SerializedName("smoking_status") val smokingStatus: String? = null,
    @SerializedName("created_at") val createdAt: String? = null
)
