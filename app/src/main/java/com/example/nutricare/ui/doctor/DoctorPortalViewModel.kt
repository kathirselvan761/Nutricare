package com.example.nutricare.ui.doctor

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.remote.AssignedPatientDetailResponse
import com.example.nutricare.data.remote.AssignedPatientResponse
import com.example.nutricare.data.remote.DoctorRecommendationCreateRequest
import com.example.nutricare.data.remote.DoctorRecommendationMealRequest
import com.example.nutricare.data.remote.DoctorRecommendationResponse
import com.example.nutricare.data.remote.DoctorRecommendationUpdateRequest
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.NutritionalAnalysisResponse
import com.example.nutricare.data.remote.NutritionalSuggestionItemResponse
import com.example.nutricare.data.remote.PatientFoodLogResponse
import com.example.nutricare.data.remote.PatientPreferenceResponse
import com.example.nutricare.data.remote.PatientQuarterlyHealthSnapshotResponse
import com.example.nutricare.data.remote.PatientWeeklyComplianceResponse
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.FoodPredictionHistoryItem
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.SyntheticFoodPredictionResponse
import com.example.nutricare.model.SyntheticProfileOption
import com.example.nutricare.validation.EmailValidator
import com.example.nutricare.validation.PasswordValidator
import kotlinx.coroutines.launch
import java.util.UUID

val DOCTOR_MEAL_TYPES = listOf(
    "Breakfast",
    "Mid-Morning",
    "Lunch",
    "Evening Snack",
    "Dinner"
)

data class DoctorEditableMeal(
    val localId: String = UUID.randomUUID().toString(),
    val mealType: String = "Breakfast",
    val mealTime: String = "",
    val foodName: String = "",
    val quantityText: String = "",
    val unit: String = "",
    val preparationNotes: String = "",
    val additionalNotes: String = ""
)

class DoctorPortalViewModel(
    private var doctorRepository: DoctorRepository? = null
) : ViewModel() {

    fun configureRepository(doctorRepository: DoctorRepository) {
        if (this.doctorRepository == null) {
            this.doctorRepository = doctorRepository
        }
    }

    var emailInput by mutableStateOf("")
    var passwordInput by mutableStateOf("")
    var emailError by mutableStateOf<String?>(null)
    var passwordError by mutableStateOf<String?>(null)
    var isLoading by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set

    var doctorProfile by mutableStateOf<DoctorSummaryResponse?>(null)
        private set
    var assignedPatients by mutableStateOf<List<AssignedPatientResponse>>(emptyList())
        private set
    var selectedPatientDetail by mutableStateOf<AssignedPatientDetailResponse?>(null)
        private set
    var selectedHealthSurvey by mutableStateOf<HealthSurveyResponse?>(null)
        private set
    var selectedDietSurvey by mutableStateOf<DietSurveyResponse?>(null)
        private set

    var selectedPatientPreferences by mutableStateOf<PatientPreferenceResponse?>(null)
        private set
    var isPreferencesLoading by mutableStateOf(false)
        private set
    var preferencesError by mutableStateOf<String?>(null)
        private set

    var selectedPatientFoodLogs by mutableStateOf<List<PatientFoodLogResponse>>(emptyList())
        private set
    var isFoodLogsLoading by mutableStateOf(false)
        private set
    var foodLogsError by mutableStateOf<String?>(null)
        private set

    var selectedPatientCompliance by mutableStateOf<List<PatientWeeklyComplianceResponse>>(emptyList())
        private set
    var isComplianceLoading by mutableStateOf(false)
        private set
    var complianceError by mutableStateOf<String?>(null)
        private set

    var selectedPatientSnapshots by mutableStateOf<List<PatientQuarterlyHealthSnapshotResponse>>(emptyList())
        private set
    var isSnapshotsLoading by mutableStateOf(false)
        private set
    var snapshotsError by mutableStateOf<String?>(null)
        private set

    var selectedPatientAiPredictions by mutableStateOf<List<FoodPredictionHistoryItem>>(emptyList())
        private set
    var isAiPredictionsLoading by mutableStateOf(false)
        private set
    var aiPredictionsError by mutableStateOf<String?>(null)
        private set

    var availableResearchDishes by mutableStateOf<List<String>>(emptyList())
        private set
    var availableResearchCuisines by mutableStateOf<List<String>>(emptyList())
        private set
    var availableSyntheticProfiles by mutableStateOf<List<SyntheticProfileOption>>(emptyList())
        private set
    var selectedResearchDish by mutableStateOf("")
        private set
    var selectedResearchCuisine by mutableStateOf("")
        private set
    var selectedSyntheticProfileId by mutableStateOf("default_research_profile")
        private set
    var isResearchCatalogLoading by mutableStateOf(false)
        private set
    var isRunningSyntheticPrediction by mutableStateOf(false)
        private set
    var syntheticPredictionError by mutableStateOf<String?>(null)
        private set
    var latestSyntheticPrediction by mutableStateOf<SyntheticFoodPredictionResponse?>(null)
        private set

    var selectedPatientRecommendations by mutableStateOf<List<DoctorRecommendationResponse>>(emptyList())
        private set
    var isRecommendationsLoading by mutableStateOf(false)
        private set
    var recommendationsError by mutableStateOf<String?>(null)
        private set

    var selectedPatientNutritionalAnalysis by mutableStateOf<NutritionalAnalysisResponse?>(null)
        private set
    var isNutritionalAnalysisLoading by mutableStateOf(false)
        private set
    var nutritionalAnalysisError by mutableStateOf<String?>(null)
        private set

    var editingSourceAnalysisId by mutableStateOf<String?>(null)
        private set

    // Recommendation Editor State (strictly independent of AI predictions)
    var editingRecommendationId by mutableStateOf<String?>(null)
        private set
    var editingRecommendationStatus by mutableStateOf("DRAFT")
        private set
    var editingSubmittedAt by mutableStateOf<String?>(null)
        private set
    var recTitle by mutableStateOf("")
    var recDietaryObjective by mutableStateOf("")
    var recSummary by mutableStateOf("")
    var recStartDate by mutableStateOf("")
    var recEndDate by mutableStateOf("")
    var recDoctorComments by mutableStateOf("")
    var recMeals by mutableStateOf<List<DoctorEditableMeal>>(emptyList())
        private set
    var isSavingRecommendation by mutableStateOf(false)
        private set
    var recommendationSaveError by mutableStateOf<String?>(null)
        private set
    var recommendationSaveSuccess by mutableStateOf<String?>(null)
        private set

    fun hasDoctorSession(): Boolean = doctorRepository?.hasDoctorSession() == true

    fun login(onSuccess: () -> Unit) {
        if (isLoading) return
        val emailRes = EmailValidator.validate(emailInput)
        val pwdErr = PasswordValidator.validateLoginPassword(passwordInput)
        emailError = emailRes.errorMessage
        passwordError = pwdErr

        if (!emailRes.isValid || pwdErr != null) {
            errorMessage = emailRes.errorMessage ?: pwdErr
            return
        }
        val repo = doctorRepository
        if (repo == null) {
            errorMessage = "Doctor authentication client is not initialized."
            return
        }

        val normalizedEmail = emailRes.normalizedEmail
        emailInput = normalizedEmail
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.loginDoctor(normalizedEmail, passwordInput)
            isLoading = false
            if (result.isSuccess) {
                doctorProfile = result.getOrNull()?.doctor
                passwordInput = ""
                onSuccess()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Doctor login failed."
            }
        }
    }

    fun loadDashboard(onUnauthorized: () -> Unit = {}) {
        val repo = doctorRepository ?: return
        if (!repo.hasDoctorSession()) {
            onUnauthorized()
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val profileRes = repo.getMyProfile()
            if (profileRes.isFailure) {
                isLoading = false
                val ex = profileRes.exceptionOrNull()
                errorMessage = ex?.message ?: "Failed to load doctor profile."
                if (ex is ApiException && (ex.statusCode == 401 || ex.statusCode == 403)) {
                    repo.logoutDoctor()
                    onUnauthorized()
                }
                return@launch
            }
            doctorProfile = profileRes.getOrNull()

            val patientsRes = repo.getAssignedPatients()
            isLoading = false
            if (patientsRes.isSuccess) {
                assignedPatients = patientsRes.getOrNull() ?: emptyList()
            } else {
                errorMessage = patientsRes.exceptionOrNull()?.message
            }
        }
    }

    fun loadAssignedPatients() {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.getAssignedPatients()
            isLoading = false
            if (result.isSuccess) {
                assignedPatients = result.getOrNull() ?: emptyList()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load assigned patients."
            }
        }
    }

    fun loadPatientDetails(patientId: String) {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.getPatientDetails(patientId)
            isLoading = false
            if (result.isSuccess) {
                val detail = result.getOrNull()
                selectedPatientDetail = detail
                selectedHealthSurvey = detail?.healthSurvey
                selectedDietSurvey = detail?.dietSurvey
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load patient details."
            }
        }
        loadPatientPreferences(patientId)
        loadPatientFoodLogs(patientId)
        loadPatientCompliance(patientId)
        loadPatientHealthSnapshots(patientId)
        loadPatientAiPredictions(patientId)
        loadPatientNutritionalAnalysis(patientId)
        loadPatientRecommendations(patientId)
    }

    fun loadPatientPreferences(patientId: String) {
        val repo = doctorRepository ?: return
        isPreferencesLoading = true
        preferencesError = null
        viewModelScope.launch {
            val result = repo.getPatientPreferences(patientId)
            isPreferencesLoading = false
            if (result.isSuccess) {
                selectedPatientPreferences = result.getOrNull()
            } else {
                val ex = result.exceptionOrNull()
                if (ex is ApiException && ex.statusCode == 404) {
                    selectedPatientPreferences = null
                } else {
                    preferencesError = ex?.message ?: "Failed to load dietary preferences."
                }
            }
        }
    }

    fun loadPatientFoodLogs(patientId: String) {
        val repo = doctorRepository ?: return
        isFoodLogsLoading = true
        foodLogsError = null
        viewModelScope.launch {
            val result = repo.getPatientFoodLogs(patientId)
            isFoodLogsLoading = false
            if (result.isSuccess) {
                selectedPatientFoodLogs = result.getOrNull() ?: emptyList()
            } else {
                foodLogsError = result.exceptionOrNull()?.message ?: "Failed to load food logs."
            }
        }
    }

    fun loadPatientCompliance(patientId: String) {
        val repo = doctorRepository ?: return
        isComplianceLoading = true
        complianceError = null
        viewModelScope.launch {
            val result = repo.getPatientComplianceHistory(patientId)
            isComplianceLoading = false
            if (result.isSuccess) {
                selectedPatientCompliance = result.getOrNull() ?: emptyList()
            } else {
                complianceError = result.exceptionOrNull()?.message ?: "Failed to load compliance history."
            }
        }
    }

    fun loadPatientHealthSnapshots(patientId: String) {
        val repo = doctorRepository ?: return
        isSnapshotsLoading = true
        snapshotsError = null
        viewModelScope.launch {
            val result = repo.getPatientHealthSnapshots(patientId)
            isSnapshotsLoading = false
            if (result.isSuccess) {
                selectedPatientSnapshots = result.getOrNull() ?: emptyList()
            } else {
                snapshotsError = result.exceptionOrNull()?.message ?: "Failed to load health snapshots."
            }
        }
    }

    fun loadPatientAiPredictions(patientId: String) {
        val repo = doctorRepository ?: return
        isAiPredictionsLoading = true
        aiPredictionsError = null
        if (availableResearchDishes.isEmpty() || availableResearchCuisines.isEmpty()) {
            loadSyntheticFoodCatalog()
        }
        viewModelScope.launch {
            val result = repo.getPatientFoodResearchPredictions(patientId)
            isAiPredictionsLoading = false
            if (result.isSuccess) {
                selectedPatientAiPredictions = result.getOrNull()?.items ?: emptyList()
            } else {
                aiPredictionsError = result.exceptionOrNull()?.message ?: "Failed to load AI research results."
            }
        }
    }

    fun loadSyntheticFoodCatalog() {
        val repo = doctorRepository ?: return
        if (isResearchCatalogLoading) return
        isResearchCatalogLoading = true
        viewModelScope.launch {
            val result = repo.getSyntheticFoodCatalog()
            isResearchCatalogLoading = false
            if (result.isSuccess) {
                val catalog = result.getOrNull() ?: return@launch
                availableResearchDishes = catalog.dishNames
                availableResearchCuisines = catalog.cuisineTypes
                availableSyntheticProfiles = catalog.syntheticProfiles
                if (selectedResearchDish.isBlank() && catalog.dishNames.isNotEmpty()) {
                    selectedResearchDish = catalog.dishNames.first()
                }
                if (selectedResearchCuisine.isBlank() && catalog.cuisineTypes.isNotEmpty()) {
                    selectedResearchCuisine = catalog.cuisineTypes.first()
                }
                if (catalog.syntheticProfiles.isNotEmpty() &&
                    catalog.syntheticProfiles.none { it.id == selectedSyntheticProfileId }
                ) {
                    selectedSyntheticProfileId = catalog.syntheticProfiles.first().id
                }
            }
        }
    }

    fun selectResearchDish(dish: String) {
        selectedResearchDish = dish
        syntheticPredictionError = null
    }

    fun selectResearchCuisine(cuisine: String) {
        selectedResearchCuisine = cuisine
        syntheticPredictionError = null
    }

    fun selectSyntheticProfile(profileId: String) {
        selectedSyntheticProfileId = profileId
        syntheticPredictionError = null
    }

    fun runSyntheticFoodPrediction(patientId: String) {
        val repo = doctorRepository ?: return
        if (selectedResearchDish.isBlank() || selectedResearchCuisine.isBlank()) {
            syntheticPredictionError = "Select a candidate dish and cuisine type first."
            return
        }
        isRunningSyntheticPrediction = true
        syntheticPredictionError = null
        viewModelScope.launch {
            val result = repo.runSyntheticFoodPrediction(
                patientId = patientId,
                dishName = selectedResearchDish,
                cuisineType = selectedResearchCuisine,
                syntheticProfileId = selectedSyntheticProfileId
            )
            isRunningSyntheticPrediction = false
            if (result.isSuccess) {
                latestSyntheticPrediction = result.getOrNull()
                loadPatientAiPredictions(patientId)
            } else {
                syntheticPredictionError = result.exceptionOrNull()?.message
                    ?: "Failed to execute synthetic research prediction."
            }
        }
    }

    fun loadPatientRecommendations(patientId: String) {
        val repo = doctorRepository ?: return
        isRecommendationsLoading = true
        recommendationsError = null
        viewModelScope.launch {
            val result = repo.listPatientRecommendations(patientId)
            isRecommendationsLoading = false
            if (result.isSuccess) {
                selectedPatientRecommendations = result.getOrNull() ?: emptyList()
            } else {
                recommendationsError = result.exceptionOrNull()?.message ?: "Failed to load dietary recommendations."
            }
        }
    }

    fun loadPatientNutritionalAnalysis(patientId: String) {
        val repo = doctorRepository ?: return
        isNutritionalAnalysisLoading = true
        nutritionalAnalysisError = null
        viewModelScope.launch {
            val result = repo.getPatientNutritionalAnalysis(patientId)
            isNutritionalAnalysisLoading = false
            if (result.isSuccess) {
                selectedPatientNutritionalAnalysis = result.getOrNull()
            } else {
                val ex = result.exceptionOrNull()
                if (ex is ApiException && ex.statusCode == 404) {
                    selectedPatientNutritionalAnalysis = null
                } else {
                    nutritionalAnalysisError = ex?.message ?: "Failed to load nutritional analysis."
                }
            }
        }
    }

    fun refreshPatientNutritionalAnalysis(patientId: String) {
        val repo = doctorRepository ?: return
        isNutritionalAnalysisLoading = true
        nutritionalAnalysisError = null
        viewModelScope.launch {
            val result = repo.runPatientNutritionalAnalysis(patientId)
            isNutritionalAnalysisLoading = false
            if (result.isSuccess) {
                selectedPatientNutritionalAnalysis = result.getOrNull()
            } else {
                nutritionalAnalysisError = result.exceptionOrNull()?.message ?: "Failed to run nutritional analysis."
            }
        }
    }

    fun startRecommendationFromSuggestion(
        item: NutritionalSuggestionItemResponse,
        analysisId: String
    ) {
        startNewRecommendation()
        editingSourceAnalysisId = analysisId
        val mappedMealType = when (item.mealCategory) {
            "Morning Snack" -> "Mid-Morning"
            in DOCTOR_MEAL_TYPES -> item.mealCategory
            else -> "Lunch"
        }
        addMealToDraft(
            DoctorEditableMeal(
                mealType = mappedMealType,
                foodName = item.foodName,
                quantityText = "1",
                unit = item.servingSize,
                additionalNotes = "Reference: ${item.dataSource} (${item.calories.toInt()} kcal, ${item.proteinG}g protein)"
            )
        )
    }

    fun startNewRecommendation() {
        editingRecommendationId = null
        editingRecommendationStatus = "DRAFT"
        editingSubmittedAt = null
        editingSourceAnalysisId = null
        recTitle = ""
        recDietaryObjective = ""
        recSummary = ""
        recStartDate = ""
        recEndDate = ""
        recDoctorComments = ""
        recMeals = emptyList()
        recommendationSaveError = null
        recommendationSaveSuccess = null
    }

    fun openRecommendation(rec: DoctorRecommendationResponse) {
        editingRecommendationId = rec.id
        editingRecommendationStatus = rec.status
        editingSubmittedAt = rec.submittedAt
        recTitle = rec.title
        recDietaryObjective = rec.dietaryObjective ?: ""
        recSummary = rec.summary ?: ""
        recStartDate = rec.startDate ?: ""
        recEndDate = rec.endDate ?: ""
        recDoctorComments = rec.doctorComments ?: ""
        recMeals = rec.meals.mapIndexed { idx, meal ->
            DoctorEditableMeal(
                localId = meal.id.ifBlank { "meal_$idx" },
                mealType = meal.mealType,
                mealTime = meal.mealTime ?: "",
                foodName = meal.foodName,
                quantityText = meal.quantity?.let { q ->
                    if (q % 1.0 == 0.0) q.toInt().toString() else q.toString()
                } ?: "",
                unit = meal.unit ?: "",
                preparationNotes = meal.preparationNotes ?: "",
                additionalNotes = meal.additionalNotes ?: ""
            )
        }
        recommendationSaveError = null
        recommendationSaveSuccess = null
    }

    fun addMealToDraft(meal: DoctorEditableMeal) {
        if (editingRecommendationStatus != "DRAFT") return
        recMeals = recMeals + meal
        recommendationSaveError = null
    }

    fun updateMealInDraft(index: Int, meal: DoctorEditableMeal) {
        if (editingRecommendationStatus != "DRAFT") return
        if (index !in recMeals.indices) return
        recMeals = recMeals.toMutableList().apply { set(index, meal) }
        recommendationSaveError = null
    }

    fun removeMealFromDraft(index: Int) {
        if (editingRecommendationStatus != "DRAFT") return
        if (index !in recMeals.indices) return
        recMeals = recMeals.toMutableList().apply { removeAt(index) }
        recommendationSaveError = null
    }

    fun clearRecommendationFeedback() {
        recommendationSaveError = null
        recommendationSaveSuccess = null
    }

    fun validateRecommendationForm(requireMeals: Boolean): String? {
        if (recTitle.trim().isEmpty()) {
            return "Recommendation title is required."
        }
        val start = recStartDate.trim()
        val end = recEndDate.trim()
        val dateRegex = Regex("^\\d{4}-\\d{2}-\\d{2}$")
        if (start.isNotEmpty() && !dateRegex.matches(start)) {
            return "Start date must be in YYYY-MM-DD format."
        }
        if (end.isNotEmpty() && !dateRegex.matches(end)) {
            return "End date must be in YYYY-MM-DD format."
        }
        if (start.isNotEmpty() && end.isNotEmpty() && end < start) {
            return "End date must be on or after start date."
        }
        for ((idx, meal) in recMeals.withIndex()) {
            if (meal.foodName.trim().isEmpty()) {
                return "Meal #${idx + 1} food name is required."
            }
            if (meal.mealType !in DOCTOR_MEAL_TYPES) {
                return "Meal #${idx + 1} has an invalid meal type."
            }
            val qty = meal.quantityText.trim()
            if (qty.isNotEmpty()) {
                val parsed = qty.toDoubleOrNull()
                if (parsed == null || parsed <= 0.0) {
                    return "Meal #${idx + 1} quantity must be greater than 0."
                }
            }
        }
        if (requireMeals && recMeals.isEmpty()) {
            return "Add at least one meal entry before submitting the recommendation."
        }
        return null
    }

    private fun buildMealRequests(): List<DoctorRecommendationMealRequest> {
        return recMeals.mapIndexed { idx, meal ->
            DoctorRecommendationMealRequest(
                mealType = meal.mealType,
                mealTime = meal.mealTime.trim().ifEmpty { null },
                foodName = meal.foodName.trim(),
                quantity = meal.quantityText.trim().takeIf { it.isNotEmpty() }?.toDoubleOrNull(),
                unit = meal.unit.trim().ifEmpty { null },
                preparationNotes = meal.preparationNotes.trim().ifEmpty { null },
                additionalNotes = meal.additionalNotes.trim().ifEmpty { null },
                sortOrder = idx
            )
        }
    }

    fun saveDraftRecommendation(
        patientId: String,
        onSaved: (DoctorRecommendationResponse) -> Unit = {}
    ) {
        if (editingRecommendationStatus != "DRAFT") {
            recommendationSaveError = "Submitted recommendations are immutable and cannot be edited."
            return
        }
        val validationError = validateRecommendationForm(requireMeals = false)
        if (validationError != null) {
            recommendationSaveError = validationError
            return
        }
        val repo = doctorRepository ?: return
        isSavingRecommendation = true
        recommendationSaveError = null
        recommendationSaveSuccess = null

        viewModelScope.launch {
            val result = persistDraftInternal(repo, patientId)
            isSavingRecommendation = false
            if (result.isSuccess) {
                val saved = result.getOrThrow()
                openRecommendation(saved)
                recommendationSaveSuccess = "Draft saved successfully."
                loadPatientRecommendations(patientId)
                onSaved(saved)
            } else {
                recommendationSaveError = result.exceptionOrNull()?.message ?: "Failed to save draft."
            }
        }
    }

    fun submitRecommendation(
        patientId: String,
        onSubmitted: (DoctorRecommendationResponse) -> Unit = {}
    ) {
        if (editingRecommendationStatus != "DRAFT") {
            recommendationSaveError = "This recommendation has already been submitted."
            return
        }
        val validationError = validateRecommendationForm(requireMeals = true)
        if (validationError != null) {
            recommendationSaveError = validationError
            return
        }
        val repo = doctorRepository ?: return
        isSavingRecommendation = true
        recommendationSaveError = null
        recommendationSaveSuccess = null

        viewModelScope.launch {
            val draftResult = persistDraftInternal(repo, patientId)
            if (draftResult.isFailure) {
                isSavingRecommendation = false
                recommendationSaveError = draftResult.exceptionOrNull()?.message ?: "Failed to save draft before submit."
                return@launch
            }
            val savedDraft = draftResult.getOrThrow()
            val submitResult = repo.submitPatientRecommendation(patientId, savedDraft.id)
            isSavingRecommendation = false
            if (submitResult.isSuccess) {
                val submitted = submitResult.getOrThrow()
                openRecommendation(submitted)
                recommendationSaveSuccess = "Dietary recommendation submitted."
                loadPatientRecommendations(patientId)
                onSubmitted(submitted)
            } else {
                recommendationSaveError = submitResult.exceptionOrNull()?.message ?: "Failed to submit recommendation."
            }
        }
    }

    private suspend fun persistDraftInternal(
        repo: DoctorRepository,
        patientId: String
    ): Result<DoctorRecommendationResponse> {
        val mealRequests = buildMealRequests()
        val existingId = editingRecommendationId
        return if (existingId == null) {
            repo.createPatientRecommendation(
                patientId,
                DoctorRecommendationCreateRequest(
                    title = recTitle.trim(),
                    summary = recSummary.trim().ifEmpty { null },
                    dietaryObjective = recDietaryObjective.trim().ifEmpty { null },
                    startDate = recStartDate.trim().ifEmpty { null },
                    endDate = recEndDate.trim().ifEmpty { null },
                    doctorComments = recDoctorComments.trim().ifEmpty { null },
                    sourceAnalysisId = editingSourceAnalysisId,
                    meals = mealRequests
                )
            )
        } else {
            repo.updatePatientRecommendation(
                patientId,
                existingId,
                DoctorRecommendationUpdateRequest(
                    title = recTitle.trim(),
                    summary = recSummary.trim().ifEmpty { null },
                    dietaryObjective = recDietaryObjective.trim().ifEmpty { null },
                    startDate = recStartDate.trim().ifEmpty { null },
                    endDate = recEndDate.trim().ifEmpty { null },
                    doctorComments = recDoctorComments.trim().ifEmpty { null },
                    meals = mealRequests
                )
            )
        }
    }

    fun loadPatientHealthSurvey(patientId: String) {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null
        selectedHealthSurvey = null

        viewModelScope.launch {
            val result = repo.getPatientHealthSurvey(patientId)
            isLoading = false
            if (result.isSuccess) {
                selectedHealthSurvey = result.getOrNull()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load health survey."
            }
        }
    }

    fun loadPatientDietSurvey(patientId: String) {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null
        selectedDietSurvey = null

        viewModelScope.launch {
            val result = repo.getPatientDietSurvey(patientId)
            isLoading = false
            if (result.isSuccess) {
                selectedDietSurvey = result.getOrNull()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load dietary survey."
            }
        }
    }

    private fun clearSelectedPatientState() {
        selectedPatientDetail = null
        selectedHealthSurvey = null
        selectedDietSurvey = null
        selectedPatientPreferences = null
        preferencesError = null
        selectedPatientFoodLogs = emptyList()
        foodLogsError = null
        selectedPatientCompliance = emptyList()
        complianceError = null
        selectedPatientSnapshots = emptyList()
        snapshotsError = null
        selectedPatientAiPredictions = emptyList()
        aiPredictionsError = null
        latestSyntheticPrediction = null
        syntheticPredictionError = null
        selectedPatientRecommendations = emptyList()
        recommendationsError = null
        selectedPatientNutritionalAnalysis = null
        nutritionalAnalysisError = null
        startNewRecommendation()
    }

    fun logout(onComplete: () -> Unit) {
        val repo = doctorRepository
        if (repo == null) {
            doctorProfile = null
            assignedPatients = emptyList()
            clearSelectedPatientState()
            passwordInput = ""
            onComplete()
            return
        }

        viewModelScope.launch {
            repo.logoutDoctor()
            doctorProfile = null
            assignedPatients = emptyList()
            clearSelectedPatientState()
            passwordInput = ""
            errorMessage = null
            onComplete()
        }
    }
}
