package com.example.nutricare.validation

data class HealthSurveyValidationResult(
    val isValid: Boolean,
    val fieldErrors: Map<String, String> = emptyMap(),
    val firstInvalidField: String? = null,
    val firstErrorMessage: String? = null,
    val age: Int? = null,
    val heightCm: Double? = null,
    val weightKg: Double? = null,
    val waistCm: Double? = null,
    val calculatedBmi: Double? = null
)

data class DietSurveyValidationResult(
    val isValid: Boolean,
    val fieldErrors: Map<String, String> = emptyMap(),
    val firstInvalidField: String? = null,
    val firstErrorMessage: String? = null,
    val mealsPerDay: Int? = null,
    val waterIntakeMl: Int? = null
)

object FormValidator {

    fun validateRequiredText(
        rawValue: String,
        fieldLabel: String,
        minLength: Int = 1,
        maxLength: Int = 150
    ): String? {
        val trimmed = rawValue.trim()
        if (trimmed.isEmpty()) {
            return "$fieldLabel is required."
        }
        if (trimmed.length < minLength) {
            return "$fieldLabel must be at least $minLength characters."
        }
        if (trimmed.length > maxLength) {
            return "$fieldLabel must be at most $maxLength characters."
        }
        return null
    }

    fun calculateBmiIfValid(heightInput: String, weightInput: String): Double? {
        val height = heightInput.trim().toDoubleOrNull() ?: return null
        val weight = weightInput.trim().toDoubleOrNull() ?: return null
        if (height <= 40.0 || height > 250.0) return null
        if (weight <= 10.0 || weight > 300.0) return null
        val heightMeters = height / 100.0
        return weight / (heightMeters * heightMeters)
    }

    fun validateHealthSurvey(
        ageInput: String,
        genderInput: String,
        genderOptions: List<String>,
        heightInput: String,
        weightInput: String,
        waistInput: String,
        selectedDiseases: Set<String>,
        diseaseDurationInput: String,
        diseaseDurationOptions: List<String>,
        activityLevelInput: String,
        activityLevelOptions: List<String>,
        smokingStatusInput: String,
        smokingStatusOptions: List<String>
    ): HealthSurveyValidationResult {
        val errors = linkedMapOf<String, String>()

        val age = ageInput.trim().toIntOrNull()
        if (ageInput.isBlank()) {
            errors["age"] = "Age is required."
        } else if (age == null || age !in 1..120) {
            errors["age"] = "Enter a valid age between 1 and 120."
        }

        if (genderInput !in genderOptions) {
            errors["gender"] = "Please select a valid gender option."
        }

        val height = heightInput.trim().toDoubleOrNull()
        if (heightInput.isBlank()) {
            errors["height"] = "Height is required."
        } else if (height == null || height <= 40.0 || height > 250.0) {
            errors["height"] = "Enter a valid height in cm (> 40 and <= 250)."
        }

        val weight = weightInput.trim().toDoubleOrNull()
        if (weightInput.isBlank()) {
            errors["weight"] = "Weight is required."
        } else if (weight == null || weight <= 10.0 || weight > 300.0) {
            errors["weight"] = "Enter a valid weight in kg (> 10 and <= 300)."
        }

        var waist: Double? = null
        if (waistInput.isNotBlank()) {
            val parsedWaist = waistInput.trim().toDoubleOrNull()
            if (parsedWaist == null || parsedWaist <= 20.0 || parsedWaist > 200.0) {
                errors["waist"] = "Enter a valid waist measurement in cm (> 20 and <= 200)."
            } else {
                waist = parsedWaist
            }
        }

        if (selectedDiseases.isEmpty()) {
            errors["diseases"] = "Select at least one diagnosed condition or 'None'."
        }

        if (diseaseDurationInput !in diseaseDurationOptions) {
            errors["diseaseDuration"] = "Select a valid condition duration."
        }

        if (activityLevelInput !in activityLevelOptions) {
            errors["activityLevel"] = "Select a valid activity level."
        }

        if (smokingStatusInput !in smokingStatusOptions) {
            errors["smokingStatus"] = "Select a valid smoking status."
        }

        val bmi = if (!errors.containsKey("height") && !errors.containsKey("weight")) {
            calculateBmiIfValid(heightInput, weightInput)
        } else {
            null
        }

        val firstKey = errors.keys.firstOrNull()
        return HealthSurveyValidationResult(
            isValid = errors.isEmpty(),
            fieldErrors = errors,
            firstInvalidField = firstKey,
            firstErrorMessage = firstKey?.let { errors[it] },
            age = age,
            heightCm = height,
            weightKg = weight,
            waistCm = waist,
            calculatedBmi = bmi
        )
    }

    fun validateDietSurvey(
        foodPreference: String?,
        foodPreferenceOptions: List<String>,
        mealsPerDayInput: String,
        waterIntakeMlInput: String,
        foodConsumption: Map<String, String>,
        frequencyOptions: List<String>
    ): DietSurveyValidationResult {
        val errors = linkedMapOf<String, String>()

        if (foodPreference.isNullOrBlank() || foodPreference !in foodPreferenceOptions) {
            errors["foodPreference"] = "Please select a valid food preference."
        }

        val mealsPerDay: Int? = if (mealsPerDayInput.isBlank()) {
            null
        } else {
            val parsed = mealsPerDayInput.trim().toIntOrNull()
            if (parsed == null || parsed !in 1..10) {
                errors["mealsPerDay"] = "Meals per day must be between 1 and 10."
                null
            } else {
                parsed
            }
        }

        val waterIntakeMl: Int? = if (waterIntakeMlInput.isBlank()) {
            null
        } else {
            val parsed = waterIntakeMlInput.trim().toIntOrNull()
            if (parsed == null || parsed < 0 || parsed > 10000) {
                errors["waterIntake"] = "Water intake must be between 0 and 10000 ml."
                null
            } else {
                parsed
            }
        }

        if (foodConsumption.values.any { it !in frequencyOptions }) {
            errors["foodConsumption"] = "Select valid frequency options for all food groups."
        }

        val firstKey = errors.keys.firstOrNull()
        return DietSurveyValidationResult(
            isValid = errors.isEmpty(),
            fieldErrors = errors,
            firstInvalidField = firstKey,
            firstErrorMessage = firstKey?.let { errors[it] },
            mealsPerDay = mealsPerDay,
            waterIntakeMl = waterIntakeMl
        )
    }
}
