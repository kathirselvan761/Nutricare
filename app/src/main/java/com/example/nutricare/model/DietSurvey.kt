package com.example.nutricare.model

import com.google.gson.annotations.SerializedName

data class MealData(
    @SerializedName("foods") val foods: List<String> = emptyList()
)

data class DietSurvey(
    val foodPreference: String? = null,
    val allergies: List<String> = emptyList(),
    val dietaryRestrictions: List<String> = emptyList(),
    val mealsPerDay: Int? = null,
    val waterIntakeMl: Int? = null,
    val breakfast: MealData? = null,
    val lunch: MealData? = null,
    val dinner: MealData? = null,
    val snacks: MealData? = null,
    val foodConsumption: Map<String, String> = emptyMap(),
    val additionalNotes: String? = null
)

/**
 * POST /api/diet-surveys/ request body.
 * patient_id is intentionally omitted because the backend derives it from the Bearer token.
 */
data class DietSurveyCreateRequest(
    @SerializedName("food_preference") val foodPreference: String? = null,
    @SerializedName("allergies") val allergies: List<String> = emptyList(),
    @SerializedName("dietary_restrictions") val dietaryRestrictions: List<String> = emptyList(),
    @SerializedName("meals_per_day") val mealsPerDay: Int? = null,
    @SerializedName("water_intake_ml") val waterIntakeMl: Int? = null,
    @SerializedName("breakfast") val breakfast: MealData? = null,
    @SerializedName("lunch") val lunch: MealData? = null,
    @SerializedName("dinner") val dinner: MealData? = null,
    @SerializedName("snacks") val snacks: MealData? = null,
    @SerializedName("food_consumption") val foodConsumption: Map<String, String>? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null
)

/**
 * PUT /api/diet-surveys/{patient_id} request body.
 * Supports partial updates: null fields are omitted by Gson by default.
 */
data class DietSurveyUpdateRequest(
    @SerializedName("food_preference") val foodPreference: String? = null,
    @SerializedName("allergies") val allergies: List<String>? = null,
    @SerializedName("dietary_restrictions") val dietaryRestrictions: List<String>? = null,
    @SerializedName("meals_per_day") val mealsPerDay: Int? = null,
    @SerializedName("water_intake_ml") val waterIntakeMl: Int? = null,
    @SerializedName("breakfast") val breakfast: MealData? = null,
    @SerializedName("lunch") val lunch: MealData? = null,
    @SerializedName("dinner") val dinner: MealData? = null,
    @SerializedName("snacks") val snacks: MealData? = null,
    @SerializedName("food_consumption") val foodConsumption: Map<String, String>? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null
)

data class DietSurveyResponse(
    @SerializedName("id") val id: String,
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("food_preference") val foodPreference: String? = null,
    @SerializedName("allergies") val allergies: List<String> = emptyList(),
    @SerializedName("dietary_restrictions") val dietaryRestrictions: List<String> = emptyList(),
    @SerializedName("meals_per_day") val mealsPerDay: Int? = null,
    @SerializedName("water_intake_ml") val waterIntakeMl: Int? = null,
    @SerializedName("breakfast") val breakfast: MealData? = null,
    @SerializedName("lunch") val lunch: MealData? = null,
    @SerializedName("dinner") val dinner: MealData? = null,
    @SerializedName("snacks") val snacks: MealData? = null,
    @SerializedName("food_consumption") val foodConsumption: Map<String, String>? = null,
    @SerializedName("additional_notes") val additionalNotes: String? = null
)
