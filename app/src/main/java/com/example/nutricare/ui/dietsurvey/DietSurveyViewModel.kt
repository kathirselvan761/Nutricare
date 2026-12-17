package com.example.nutricare.ui.dietsurvey

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.DietSurveyRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.model.DietSurvey
import com.example.nutricare.model.DietSurveyCreateRequest
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.DietSurveyUpdateRequest
import com.example.nutricare.model.MealData
import com.example.nutricare.validation.FormValidator
import kotlinx.coroutines.launch

class DietSurveyViewModel(
    private var sessionRepository: SessionRepository? = null,
    private var dietSurveyRepository: DietSurveyRepository? = null
) : ViewModel() {

    fun configureRepositories(
        sessionRepository: SessionRepository,
        dietSurveyRepository: DietSurveyRepository
    ) {
        if (this.sessionRepository == null) {
            this.sessionRepository = sessionRepository
        }
        if (this.dietSurveyRepository == null) {
            this.dietSurveyRepository = dietSurveyRepository
        }
    }

    val foodPreferenceOptions = listOf(
        "Vegetarian",
        "Vegan",
        "Non-Vegetarian",
        "Eggetarian",
        "Pescatarian"
    )

    val allergyOptions = listOf(
        "Peanuts",
        "Milk",
        "Eggs",
        "Soy",
        "Wheat",
        "Shellfish",
        "Tree Nuts"
    )

    val restrictionOptions = listOf(
        "Gluten-free",
        "Dairy-free",
        "Low-sodium",
        "Low-sugar",
        "Lactose-free"
    )

    val frequencyOptions = listOf(
        "Daily",
        "3–4 times a week",
        "1–2 times a week",
        "Occasionally",
        "Never"
    )

    val consumptionCategories = listOf(
        "Vegetables",
        "Fruits",
        "Whole Grains",
        "Protein / Legumes",
        "Dairy / Alternatives",
        "Sugary Foods & Drinks"
    )

    // Form field states
    var foodPreference by mutableStateOf<String?>(null)
    var selectedAllergies by mutableStateOf<Set<String>>(emptySet())
    var selectedRestrictions by mutableStateOf<Set<String>>(emptySet())
    var mealsPerDayInput by mutableStateOf("")
    var waterIntakeMlInput by mutableStateOf("")

    var breakfastInput by mutableStateOf("")
    var lunchInput by mutableStateOf("")
    var dinnerInput by mutableStateOf("")
    var snacksInput by mutableStateOf("")

    var foodConsumption by mutableStateOf(
        consumptionCategories.associateWith { "Daily" }
    )

    var additionalNotesInput by mutableStateOf("")

    // UI states
    var isLoadingSurvey by mutableStateOf(false)
        private set
    var hasExistingSurvey by mutableStateOf(false)
        private set
    var isSubmitting by mutableStateOf(false)
        private set
    var submitErrorMessage by mutableStateOf<String?>(null)
        private set
    var fieldErrors by mutableStateOf<Map<String, String>>(emptyMap())
        private set
    var submitSuccessMessage by mutableStateOf<String?>(null)
        private set
    var submittedSurvey by mutableStateOf<DietSurvey?>(null)
        private set

    fun selectFoodPreference(preference: String) {
        foodPreference = if (foodPreference == preference) null else preference
        clearFieldError("foodPreference")
    }

    fun clearFieldError(fieldKey: String) {
        if (fieldErrors.containsKey(fieldKey)) {
            fieldErrors = fieldErrors - fieldKey
        }
        submitErrorMessage = null
    }

    fun toggleAllergy(allergy: String) {
        val updated = selectedAllergies.toMutableSet()
        if (!updated.add(allergy)) {
            updated.remove(allergy)
        }
        selectedAllergies = updated
    }

    fun toggleRestriction(restriction: String) {
        val updated = selectedRestrictions.toMutableSet()
        if (!updated.add(restriction)) {
            updated.remove(restriction)
        }
        selectedRestrictions = updated
    }

    fun updateFoodConsumption(category: String, frequency: String) {
        foodConsumption = foodConsumption.toMutableMap().apply {
            put(category, frequency)
        }
    }

    fun clearStatusMessages() {
        submitSuccessMessage = null
        submitErrorMessage = null
    }

    private fun parseMealInput(raw: String): MealData? {
        val items = raw.split(",")
            .map { it.trim() }
            .filter { it.isNotEmpty() }
        return if (items.isEmpty()) null else MealData(foods = items)
    }

    private fun applySurveyResponse(response: DietSurveyResponse) {
        foodPreference = response.foodPreference
        selectedAllergies = response.allergies.toSet()
        selectedRestrictions = response.dietaryRestrictions.toSet()
        mealsPerDayInput = response.mealsPerDay?.toString() ?: ""
        waterIntakeMlInput = response.waterIntakeMl?.toString() ?: ""
        breakfastInput = response.breakfast?.foods?.joinToString(", ") ?: ""
        lunchInput = response.lunch?.foods?.joinToString(", ") ?: ""
        dinnerInput = response.dinner?.foods?.joinToString(", ") ?: ""
        snacksInput = response.snacks?.foods?.joinToString(", ") ?: ""

        val mergedConsumption = consumptionCategories.associateWith { "Daily" }.toMutableMap()
        response.foodConsumption?.forEach { (k, v) -> mergedConsumption[k] = v }
        foodConsumption = mergedConsumption

        additionalNotesInput = response.additionalNotes ?: ""
        hasExistingSurvey = true
        submittedSurvey = DietSurvey(
            foodPreference = response.foodPreference,
            allergies = response.allergies,
            dietaryRestrictions = response.dietaryRestrictions,
            mealsPerDay = response.mealsPerDay,
            waterIntakeMl = response.waterIntakeMl,
            breakfast = response.breakfast,
            lunch = response.lunch,
            dinner = response.dinner,
            snacks = response.snacks,
            foodConsumption = response.foodConsumption ?: emptyMap(),
            additionalNotes = response.additionalNotes
        )
    }

    fun loadExistingSurvey() {
        val sessionRepo = sessionRepository
        val surveyRepo = dietSurveyRepository
        if (sessionRepo == null || surveyRepo == null) {
            submitErrorMessage = "Session or API client is not initialized."
            return
        }

        isLoadingSurvey = true
        submitErrorMessage = null

        viewModelScope.launch {
            val sessionResult = sessionRepo.ensureSessionInitialized()
            if (sessionResult.isFailure) {
                isLoadingSurvey = false
                submitErrorMessage = sessionResult.exceptionOrNull()?.message
                    ?: "Failed to initialize patient session."
                return@launch
            }

            val patientId = sessionResult.getOrThrow()
            val surveyResult = surveyRepo.getDietSurvey(patientId)
            isLoadingSurvey = false

            if (surveyResult.isSuccess) {
                val existing = surveyResult.getOrNull()
                if (existing != null) {
                    applySurveyResponse(existing)
                } else {
                    hasExistingSurvey = false
                }
            } else {
                submitErrorMessage = surveyResult.exceptionOrNull()?.message
                    ?: "Failed to load existing dietary survey."
            }
        }
    }

    fun submitSurvey(onSuccess: () -> Unit = {}) {
        if (isSubmitting) return
        submitErrorMessage = null
        submitSuccessMessage = null

        val validation = FormValidator.validateDietSurvey(
            foodPreference = foodPreference,
            foodPreferenceOptions = foodPreferenceOptions,
            mealsPerDayInput = mealsPerDayInput,
            waterIntakeMlInput = waterIntakeMlInput,
            foodConsumption = foodConsumption,
            frequencyOptions = frequencyOptions
        )
        fieldErrors = validation.fieldErrors
        if (!validation.isValid) {
            submitErrorMessage = validation.firstErrorMessage
            return
        }

        val mealsPerDay: Int? = validation.mealsPerDay
        val waterIntakeMl: Int? = validation.waterIntakeMl

        val sessionRepo = sessionRepository
        val surveyRepo = dietSurveyRepository
        if (sessionRepo == null || surveyRepo == null) {
            submitErrorMessage = "Session or API client is not initialized."
            return
        }

        val breakfast = parseMealInput(breakfastInput)
        val lunch = parseMealInput(lunchInput)
        val dinner = parseMealInput(dinnerInput)
        val snacks = parseMealInput(snacksInput)
        val notes = additionalNotesInput.trim().ifBlank { null }
        val allergiesList = selectedAllergies.toList()
        val restrictionsList = selectedRestrictions.toList()
        val consumptionMap = foodConsumption.toMap()

        isSubmitting = true
        viewModelScope.launch {
            val sessionResult = sessionRepo.ensureSessionInitialized()
            if (sessionResult.isFailure) {
                isSubmitting = false
                submitErrorMessage = sessionResult.exceptionOrNull()?.message
                    ?: "Failed to initialize patient session."
                return@launch
            }

            val patientId = sessionResult.getOrThrow()

            val apiResult = if (hasExistingSurvey) {
                val updateRequest = DietSurveyUpdateRequest(
                    foodPreference = foodPreference,
                    allergies = allergiesList,
                    dietaryRestrictions = restrictionsList,
                    mealsPerDay = mealsPerDay,
                    waterIntakeMl = waterIntakeMl,
                    breakfast = breakfast,
                    lunch = lunch,
                    dinner = dinner,
                    snacks = snacks,
                    foodConsumption = consumptionMap,
                    additionalNotes = notes
                )
                surveyRepo.updateDietSurvey(patientId, updateRequest)
            } else {
                val createRequest = DietSurveyCreateRequest(
                    foodPreference = foodPreference,
                    allergies = allergiesList,
                    dietaryRestrictions = restrictionsList,
                    mealsPerDay = mealsPerDay,
                    waterIntakeMl = waterIntakeMl,
                    breakfast = breakfast,
                    lunch = lunch,
                    dinner = dinner,
                    snacks = snacks,
                    foodConsumption = consumptionMap,
                    additionalNotes = notes
                )
                surveyRepo.createDietSurvey(createRequest)
            }

            isSubmitting = false

            if (apiResult.isSuccess) {
                val saved = apiResult.getOrThrow()
                val wasUpdate = hasExistingSurvey
                applySurveyResponse(saved)
                submitSuccessMessage = if (wasUpdate) {
                    "Dietary survey updated on server!"
                } else {
                    "Dietary survey saved to server!"
                }
                onSuccess()
            } else {
                submitErrorMessage = apiResult.exceptionOrNull()?.message
                    ?: "Failed to save dietary survey."
            }
        }
    }

    fun resetForm() {
        foodPreference = null
        selectedAllergies = emptySet()
        selectedRestrictions = emptySet()
        mealsPerDayInput = ""
        waterIntakeMlInput = ""
        breakfastInput = ""
        lunchInput = ""
        dinnerInput = ""
        snacksInput = ""
        foodConsumption = consumptionCategories.associateWith { "Daily" }
        additionalNotesInput = ""
        hasExistingSurvey = false
        submitErrorMessage = null
        submitSuccessMessage = null
    }
}
