package com.example.nutricare.ui.healthsurvey

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.HealthSurveyRepository
import com.example.nutricare.model.HealthSurvey
import kotlinx.coroutines.launch

class HealthSurveyViewModel(
    private val authRepository: AuthRepository = AuthRepository(),
    private val healthSurveyRepository: HealthSurveyRepository = HealthSurveyRepository()
) : ViewModel() {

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
    var isSubmitting by mutableStateOf(false)
    var submitSuccessMessage by mutableStateOf<String?>(null)
    var submitErrorMessage by mutableStateOf<String?>(null)

    // Survey history states
    var surveyHistory by mutableStateOf<List<HealthSurvey>>(emptyList())
    var isLoadingHistory by mutableStateOf(false)
    var historyErrorMessage by mutableStateOf<String?>(null)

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

    fun submitSurvey(onSuccess: () -> Unit) {
        val patientId = authRepository.currentUser?.uid
        if (patientId.isNullOrBlank()) {
            submitErrorMessage = "Patient authentication error. Please re-login."
            return
        }

        val age = ageInput.toIntOrNull()
        if (age == null || age <= 0 || age > 120) {
            submitErrorMessage = "Please enter a valid age (1 - 120)"
            return
        }

        val height = heightInput.toDoubleOrNull()
        if (height == null || height <= 40.0 || height > 250.0) {
            submitErrorMessage = "Please enter a valid height in cm (40 - 250)"
            return
        }

        val weight = weightInput.toDoubleOrNull()
        if (weight == null || weight <= 10.0 || weight > 300.0) {
            submitErrorMessage = "Please enter a valid weight in kg (10 - 300)"
            return
        }

        val waist = waistInput.toDoubleOrNull()
        if (waistInput.isNotBlank() && (waist == null || waist <= 20.0 || waist > 200.0)) {
            submitErrorMessage = "Please enter a valid waist measurement in cm"
            return
        }

        if (selectedDiseases.isEmpty()) {
            submitErrorMessage = "Please select at least one disease option or 'None'"
            return
        }

        isSubmitting = true
        submitErrorMessage = null
        submitSuccessMessage = null

        val survey = HealthSurvey(
            patientId = patientId,
            age = age,
            gender = genderInput,
            heightCm = height,
            weightKg = weight,
            waistCm = waist,
            diagnosedDiseases = selectedDiseases.toList(),
            diseaseDuration = diseaseDurationInput,
            currentMedications = medicationsInput.trim(),
            familyMedicalHistory = familyHistoryInput.trim(),
            physicalActivityLevel = activityLevelInput,
            smokingStatus = smokingStatusInput,
            submittedAt = System.currentTimeMillis()
        )

        viewModelScope.launch {
            val result = healthSurveyRepository.saveHealthSurvey(survey)
            isSubmitting = false
            if (result.isSuccess) {
                submitSuccessMessage = "Health survey submitted successfully!"
                onSuccess()
            } else {
                submitErrorMessage = result.exceptionOrNull()?.localizedMessage ?: "Failed to submit survey"
            }
        }
    }

    fun fetchSurveyHistory() {
        val patientId = authRepository.currentUser?.uid ?: return
        isLoadingHistory = true
        historyErrorMessage = null

        viewModelScope.launch {
            val result = healthSurveyRepository.getSurveysByPatientId(patientId)
            isLoadingHistory = false
            if (result.isSuccess) {
                surveyHistory = result.getOrNull() ?: emptyList()
            } else {
                historyErrorMessage = result.exceptionOrNull()?.localizedMessage ?: "Failed to load survey history"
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
        submitErrorMessage = null
        submitSuccessMessage = null
    }
}
