package com.example.nutricare.ui.healthsurvey

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.HealthSurveyRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.model.HealthSurvey
import com.example.nutricare.model.HealthSurveyCreateRequest
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.HealthSurveyUpdateRequest
import com.example.nutricare.validation.FormValidator
import kotlinx.coroutines.launch

class HealthSurveyViewModel(
    private var sessionRepository: SessionRepository? = null,
    private var healthSurveyRepository: HealthSurveyRepository? = null
) : ViewModel() {

    fun configureRepositories(
        sessionRepository: SessionRepository,
        healthSurveyRepository: HealthSurveyRepository
    ) {
        if (this.sessionRepository == null) {
            this.sessionRepository = sessionRepository
        }
        if (this.healthSurveyRepository == null) {
            this.healthSurveyRepository = healthSurveyRepository
        }
    }

    // Form inputs
    var ageInput by mutableStateOf("")
    var genderInput by mutableStateOf("Male")
    var heightInput by mutableStateOf("")
    var weightInput by mutableStateOf("")
    var waistInput by mutableStateOf("")

    // Diagnosed diseases selection
    var selectedDiseases by mutableStateOf(setOf<String>())

    var diseaseDurationInput by mutableStateOf("N/A")
    var medicationsInput by mutableStateOf("")
    var familyHistoryInput by mutableStateOf("")
    var activityLevelInput by mutableStateOf("Moderately Active")
    var smokingStatusInput by mutableStateOf("Non-smoker")

    // UI states
    var isLoadingSurvey by mutableStateOf(false)
        private set
    var hasExistingSurvey by mutableStateOf(false)
        private set
    var isSubmitting by mutableStateOf(false)
        private set
    var submitSuccessMessage by mutableStateOf<String?>(null)
        private set
    var submitErrorMessage by mutableStateOf<String?>(null)
        private set
    var fieldErrors by mutableStateOf<Map<String, String>>(emptyMap())
        private set

    // Survey history states
    var surveyHistory by mutableStateOf<List<HealthSurvey>>(emptyList())
        private set
    var isLoadingHistory by mutableStateOf(false)
        private set
    var historyErrorMessage by mutableStateOf<String?>(null)
        private set

    val availableDiseases = listOf(
        "Diabetes",
        "Hypertension",
        "Heart Disease",
        "Obesity",
        "Chronic Kidney Disease",
        "MASLD",
        "Other NCDs",
        "None"
    )

    val genderOptions = listOf("Male", "Female", "Other")
    val diseaseDurationOptions = listOf("N/A", "< 1 year", "1-5 years", "5-10 years", "> 10 years")
    val activityLevelOptions = listOf("Sedentary", "Lightly Active", "Moderately Active", "Very Active")
    val smokingStatusOptions = listOf("Non-smoker", "Former smoker", "Current smoker")

    fun toggleDisease(disease: String) {
        if (disease == "None") {
            selectedDiseases = if (selectedDiseases.contains("None")) emptySet() else setOf("None")
        } else {
            val updated = selectedDiseases.toMutableSet()
            updated.remove("None")
            if (updated.contains(disease)) {
                updated.remove(disease)
            } else {
                updated.add(disease)
            }
            selectedDiseases = updated
        }
    }

    fun clearStatusMessages() {
        submitSuccessMessage = null
        submitErrorMessage = null
    }

    fun clearFieldError(fieldKey: String) {
        if (fieldErrors.containsKey(fieldKey)) {
            fieldErrors = fieldErrors - fieldKey
        }
        submitErrorMessage = null
    }

    fun computedBmi(): Double? = FormValidator.calculateBmiIfValid(heightInput, weightInput)

    private fun parseMedications(raw: String): List<String> {
        return raw.split(",")
            .map { it.trim() }
            .filter { it.isNotEmpty() }
    }

    private fun toUiModel(response: HealthSurveyResponse): HealthSurvey {
        return HealthSurvey(
            id = response.id,
            patientId = response.patientId,
            age = response.age ?: 0,
            gender = response.gender ?: "",
            heightCm = response.heightCm ?: 0.0,
            weightKg = response.weightKg ?: 0.0,
            waistCm = response.waistCm,
            diagnosedDiseases = response.diagnosedConditions,
            diseaseDuration = response.diseaseDuration ?: "",
            currentMedications = response.medications.joinToString(", "),
            familyMedicalHistory = response.familyHistory ?: "",
            physicalActivityLevel = response.activityLevel ?: "",
            smokingStatus = response.smokingStatus ?: ""
        )
    }

    private fun applySurveyResponse(response: HealthSurveyResponse) {
        ageInput = response.age?.toString() ?: ""
        genderInput = response.gender?.takeIf { it in genderOptions } ?: "Male"
        heightInput = response.heightCm?.toString() ?: ""
        weightInput = response.weightKg?.toString() ?: ""
        waistInput = response.waistCm?.toString() ?: ""
        selectedDiseases = response.diagnosedConditions.toSet()
        diseaseDurationInput = response.diseaseDuration?.takeIf { it in diseaseDurationOptions } ?: "N/A"
        medicationsInput = response.medications.joinToString(", ")
        familyHistoryInput = response.familyHistory ?: ""
        activityLevelInput = response.activityLevel?.takeIf { it in activityLevelOptions } ?: "Moderately Active"
        smokingStatusInput = response.smokingStatus?.takeIf { it in smokingStatusOptions } ?: "Non-smoker"
        hasExistingSurvey = true
        surveyHistory = listOf(toUiModel(response))
    }

    fun loadExistingSurvey() {
        val sessionRepo = sessionRepository
        val surveyRepo = healthSurveyRepository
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
            val surveyResult = surveyRepo.getHealthSurvey(patientId)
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
                    ?: "Failed to load existing health survey."
            }
        }
    }

    fun submitSurvey(onSuccess: () -> Unit = {}) {
        if (isSubmitting) return
        submitErrorMessage = null
        submitSuccessMessage = null

        val validation = FormValidator.validateHealthSurvey(
            ageInput = ageInput,
            genderInput = genderInput,
            genderOptions = genderOptions,
            heightInput = heightInput,
            weightInput = weightInput,
            waistInput = waistInput,
            selectedDiseases = selectedDiseases,
            diseaseDurationInput = diseaseDurationInput,
            diseaseDurationOptions = diseaseDurationOptions,
            activityLevelInput = activityLevelInput,
            activityLevelOptions = activityLevelOptions,
            smokingStatusInput = smokingStatusInput,
            smokingStatusOptions = smokingStatusOptions
        )
        fieldErrors = validation.fieldErrors
        if (!validation.isValid) {
            submitErrorMessage = validation.firstErrorMessage
            return
        }

        val age = validation.age!!
        val height = validation.heightCm!!
        val weight = validation.weightKg!!
        val waist = validation.waistCm

        val sessionRepo = sessionRepository
        val surveyRepo = healthSurveyRepository
        if (sessionRepo == null || surveyRepo == null) {
            submitErrorMessage = "Session or API client is not initialized."
            return
        }

        val medicationsList = parseMedications(medicationsInput)
        val conditionsList = selectedDiseases.toList()
        val familyHistory = familyHistoryInput.trim().ifBlank { null }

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
                val updateRequest = HealthSurveyUpdateRequest(
                    age = age,
                    gender = genderInput,
                    heightCm = height,
                    weightKg = weight,
                    waistCm = waist,
                    diagnosedConditions = conditionsList,
                    diseaseDuration = diseaseDurationInput,
                    medications = medicationsList,
                    familyHistory = familyHistory,
                    activityLevel = activityLevelInput,
                    smokingStatus = smokingStatusInput
                )
                surveyRepo.updateHealthSurvey(patientId, updateRequest)
            } else {
                val createRequest = HealthSurveyCreateRequest(
                    age = age,
                    gender = genderInput,
                    heightCm = height,
                    weightKg = weight,
                    waistCm = waist,
                    diagnosedConditions = conditionsList,
                    diseaseDuration = diseaseDurationInput,
                    medications = medicationsList,
                    familyHistory = familyHistory,
                    activityLevel = activityLevelInput,
                    smokingStatus = smokingStatusInput
                )
                surveyRepo.createHealthSurvey(createRequest)
            }

            isSubmitting = false

            if (apiResult.isSuccess) {
                val saved = apiResult.getOrThrow()
                val wasUpdate = hasExistingSurvey
                applySurveyResponse(saved)
                submitSuccessMessage = if (wasUpdate) {
                    "Health survey updated on server!"
                } else {
                    "Health survey saved to server!"
                }
                onSuccess()
            } else {
                submitErrorMessage = apiResult.exceptionOrNull()?.message
                    ?: "Failed to submit health survey."
            }
        }
    }

    fun fetchSurveyHistory() {
        val sessionRepo = sessionRepository
        val surveyRepo = healthSurveyRepository
        if (sessionRepo == null || surveyRepo == null) {
            historyErrorMessage = "Session or API client is not initialized."
            return
        }

        isLoadingHistory = true
        historyErrorMessage = null

        viewModelScope.launch {
            val sessionResult = sessionRepo.ensureSessionInitialized()
            if (sessionResult.isFailure) {
                isLoadingHistory = false
                historyErrorMessage = sessionResult.exceptionOrNull()?.message
                    ?: "Failed to initialize patient session."
                return@launch
            }

            val patientId = sessionResult.getOrThrow()
            val result = surveyRepo.getHealthSurvey(patientId)
            isLoadingHistory = false

            if (result.isSuccess) {
                val latest = result.getOrNull()
                surveyHistory = if (latest != null) listOf(toUiModel(latest)) else emptyList()
            } else {
                historyErrorMessage = result.exceptionOrNull()?.message
                    ?: "Failed to load survey history."
            }
        }
    }

    fun resetForm() {
        ageInput = ""
        genderInput = "Male"
        heightInput = ""
        weightInput = ""
        waistInput = ""
        selectedDiseases = emptySet()
        diseaseDurationInput = "N/A"
        medicationsInput = ""
        familyHistoryInput = ""
        activityLevelInput = "Moderately Active"
        smokingStatusInput = "Non-smoker"
        hasExistingSurvey = false
        submitErrorMessage = null
        submitSuccessMessage = null
    }
}
