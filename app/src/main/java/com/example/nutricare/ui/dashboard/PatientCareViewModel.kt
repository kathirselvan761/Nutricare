package com.example.nutricare.ui.dashboard

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.NutritionRepository
import com.example.nutricare.data.remote.DietaryMonitoringCreateRequest
import com.example.nutricare.data.remote.DietaryMonitoringDto
import com.example.nutricare.data.remote.DiseaseExplanationDto
import com.example.nutricare.data.remote.DoctorReviewRequestDto
import com.example.nutricare.data.remote.EducationalMealPlanDto
import com.example.nutricare.data.remote.FoodAlternativesResultDto
import com.example.nutricare.data.remote.FoodAnalysisRecordDto
import com.example.nutricare.data.remote.FoodLogCreateRequest
import com.example.nutricare.data.remote.FoodLogResponseDto
import com.example.nutricare.data.remote.MLStatusDto
import com.example.nutricare.data.remote.MLSyntheticCombinedRequestDto
import com.example.nutricare.data.remote.MLSyntheticCombinedResultDto
import com.example.nutricare.data.remote.NotificationCreateRequest
import com.example.nutricare.data.remote.NotificationDto
import com.example.nutricare.data.remote.NotificationPreferenceDto
import com.example.nutricare.data.remote.NotificationPreferenceUpdateRequest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class PatientCareUiState(
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val statusMessage: String? = null,
    val foodLogs: List<FoodLogResponseDto> = emptyList(),
    val analyses: List<FoodAnalysisRecordDto> = emptyList(),
    val mealPlans: List<EducationalMealPlanDto> = emptyList(),
    val reviews: List<DoctorReviewRequestDto> = emptyList(),
    val monitoringLogs: List<DietaryMonitoringDto> = emptyList(),
    val notifications: List<NotificationDto> = emptyList(),
    val notificationPreferences: NotificationPreferenceDto? = null,
    val diseaseExplanation: DiseaseExplanationDto? = null,
    val foodAlternatives: FoodAlternativesResultDto? = null,
    val mlStatus: MLStatusDto? = null,
    val mlSyntheticResult: MLSyntheticCombinedResultDto? = null
)

class PatientCareViewModel(
    private var nutritionRepository: NutritionRepository? = null
) : ViewModel() {

    fun configureRepository(repository: NutritionRepository) {
        if (nutritionRepository == null) {
            nutritionRepository = repository
        }
    }

    private val _uiState = MutableStateFlow(PatientCareUiState())
    val uiState: StateFlow<PatientCareUiState> = _uiState.asStateFlow()

    fun refreshDietAndAnalysis() {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val logs = repo.listFoodLogs()
            val analyses = repo.listAnalyses()
            val plans = repo.listMealPlans()
            val reviews = repo.listPatientReviews()
            _uiState.update {
                it.copy(
                    isLoading = false,
                    foodLogs = logs.getOrDefault(it.foodLogs),
                    analyses = analyses.getOrDefault(it.analyses),
                    mealPlans = plans.getOrDefault(it.mealPlans),
                    reviews = reviews.getOrDefault(it.reviews),
                    errorMessage = logs.exceptionOrNull()?.message
                        ?: analyses.exceptionOrNull()?.message
                        ?: plans.exceptionOrNull()?.message
                        ?: reviews.exceptionOrNull()?.message
                )
            }
        }
    }

    fun addFoodLog(
        mealDate: String,
        mealType: String,
        foodName: String,
        quantity: Double,
        quantityUnit: String,
        preparationMethod: String? = null
    ) {
        val repo = nutritionRepository ?: return
        if (foodName.isBlank() || quantity <= 0.0) {
            _uiState.update { it.copy(errorMessage = "Enter a valid food name and positive quantity.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null, statusMessage = null) }
            repo.createFoodLog(
                FoodLogCreateRequest(
                    mealDate = mealDate.trim().ifBlank { "2026-12-17" },
                    mealType = mealType.trim().ifBlank { "lunch" },
                    foodName = foodName.trim(),
                    quantity = quantity,
                    quantityUnit = quantityUnit.trim().ifBlank { "g" },
                    preparationMethod = preparationMethod?.trim()?.ifBlank { null }
                )
            ).onSuccess {
                _uiState.update { it.copy(statusMessage = "Food log saved.") }
                refreshDietAndAnalysis()
            }.onFailure { err ->
                _uiState.update { it.copy(isLoading = false, errorMessage = err.message) }
            }
        }
    }

    fun runCompleteAnalysis(query: String, planScope: String = "daily", language: String = "auto") {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null, statusMessage = null) }
            repo.runCompleteAnalysis(
                query = query.trim().ifBlank { "Analyze my logged foods and suggest educational plan." },
                planScope = planScope,
                language = language
            ).onSuccess { result ->
                _uiState.update {
                    it.copy(
                        statusMessage = "Analysis saved (State: ${result.approvalState}, clinical_use_allowed=${result.clinicalUseAllowed})."
                    )
                }
                refreshDietAndAnalysis()
            }.onFailure { err ->
                _uiState.update { it.copy(isLoading = false, errorMessage = err.message) }
            }
        }
    }

    fun loadMonitoring() {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repo.listDailyMonitoring()
                .onSuccess { list -> _uiState.update { it.copy(isLoading = false, monitoringLogs = list) } }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    fun saveMonitoring(
        logDate: String,
        waterMl: Int,
        activityMinutes: Int,
        symptomsNotes: String?,
        plannedCount: Int,
        completedCount: Int
    ) {
        val repo = nutritionRepository ?: return
        val planned = (0 until plannedCount.coerceAtLeast(0)).map { mapOf("slot" to "meal_$it") }
        val completed = (0 until completedCount.coerceAtLeast(0)).map { mapOf("slot" to "meal_$it") }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null, statusMessage = null) }
            repo.saveDailyMonitoring(
                DietaryMonitoringCreateRequest(
                    logDate = logDate.trim().ifBlank { "2026-12-17" },
                    waterIntakeMl = waterMl.coerceAtLeast(0),
                    activityMinutes = activityMinutes.coerceAtLeast(0),
                    symptomsNotes = symptomsNotes?.trim()?.ifBlank { null },
                    plannedMeals = planned,
                    completedMeals = completed
                )
            ).onSuccess { saved ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        monitoringLogs = listOf(saved) + it.monitoringLogs.filterNot { m -> m.logDate == saved.logDate },
                        statusMessage = "Monitoring saved for ${saved.logDate}."
                    )
                }
            }.onFailure { err ->
                _uiState.update { it.copy(isLoading = false, errorMessage = err.message) }
            }
        }
    }

    fun loadNotificationsAndPreferences() {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val notifs = repo.listNotifications()
            val prefs = repo.getPreferences()
            _uiState.update {
                it.copy(
                    isLoading = false,
                    notifications = notifs.getOrDefault(it.notifications),
                    notificationPreferences = prefs.getOrNull() ?: it.notificationPreferences,
                    errorMessage = notifs.exceptionOrNull()?.message ?: prefs.exceptionOrNull()?.message
                )
            }
        }
    }

    fun markNotificationRead(id: String) {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            repo.markNotificationRead(id)
                .onSuccess { updated ->
                    _uiState.update { st ->
                        st.copy(notifications = st.notifications.map { if (it.id == id) updated else it })
                    }
                }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun cancelNotification(id: String) {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            repo.cancelNotification(id)
                .onSuccess {
                    _uiState.update { st ->
                        st.copy(notifications = st.notifications.filterNot { it.id == id })
                    }
                }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun createReminderNotification(
        type: String,
        title: String,
        message: String,
        dedupKey: String? = null,
        onScheduled: ((NotificationDto) -> Unit)? = null
    ) {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(errorMessage = null, statusMessage = null) }
            repo.createNotification(
                NotificationCreateRequest(
                    notificationType = type,
                    title = title,
                    message = message,
                    dedupKey = dedupKey
                )
            ).onSuccess { created ->
                _uiState.update { st ->
                    val merged = listOf(created) + st.notifications.filterNot { it.id == created.id }
                    st.copy(notifications = merged, statusMessage = "Reminder saved.")
                }
                onScheduled?.invoke(created)
            }.onFailure { err ->
                _uiState.update { it.copy(errorMessage = err.message) }
            }
        }
    }

    fun updatePreferences(update: NotificationPreferenceUpdateRequest) {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            repo.updatePreferences(update)
                .onSuccess { prefs -> _uiState.update { it.copy(notificationPreferences = prefs, statusMessage = "Preferences updated.") } }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun lookupDiseaseExplanation(disease: String) {
        val repo = nutritionRepository ?: return
        val cleaned = disease.trim()
        if (cleaned.isEmpty()) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repo.explainDisease(cleaned)
                .onSuccess { exp -> _uiState.update { it.copy(isLoading = false, diseaseExplanation = exp) } }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    fun lookupFoodAlternatives(foodName: String) {
        val repo = nutritionRepository ?: return
        val cleaned = foodName.trim()
        if (cleaned.isEmpty()) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repo.getFoodAlternatives(cleaned)
                .onSuccess { alts -> _uiState.update { it.copy(isLoading = false, foodAlternatives = alts) } }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    fun loadMlStatus() {
        val repo = nutritionRepository ?: return
        viewModelScope.launch {
            repo.getMlStatus()
                .onSuccess { st -> _uiState.update { it.copy(mlStatus = st, errorMessage = null) } }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun runSyntheticMlDiagnostic() {
        val repo = nutritionRepository ?: return
        val payload = MLSyntheticCombinedRequestDto(
            syntheticData = true,
            food = mapOf(
                "age" to 35,
                "calculated_bmi" to 26.5,
                "recorded_condition_count" to 1,
                "condition_status_unknown" to 0,
                "has_hypertension" to 1,
                "has_type2_diabetes" to 0,
                "has_high_cholesterol" to 0,
                "has_prediabetes" to 0,
                "has_anemia" to 0,
                "has_obesity" to 0,
                "has_lactose_intolerance" to 0,
                "has_pcos" to 0,
                "has_ibs" to 0,
                "has_thyroid" to 0,
                "has_gluten_intolerance" to 0,
                "hour_sin" to 0.0,
                "hour_cos" to -1.0,
                "gender" to "female",
                "activity_level" to "lightly_active",
                "fitness_goal" to "gain_muscle",
                "dietary_restrictions" to "halal",
                "allergies" to "eggs",
                "cuisine_preferences" to "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                "dish_name" to "aloo gobi",
                "cuisine_type" to "ambiguous",
                "context_time_of_day" to "10",
                "context_day" to "0",
                "context_season" to "autumn"
            ),
            compliance = mapOf(
                "health_compliance_rate" to 0.78,
                "previous_week_compliance" to 0.7,
                "weekly_compliance_change" to 0.05,
                "compliance_rolling_3weeks" to 0.75,
                "compliance_rolling_4weeks" to 0.72,
                "compliance_std_4weeks" to 0.08,
                "month" to 12,
                "week_of_year" to 50
            ),
            health = mapOf(
                "current_bmi" to 26.5,
                "bmi_change" to -0.3,
                "condition_severity_change" to 0,
                "nutritional_gap_score" to 0.25,
                "compliance_rate" to 0.78,
                "compliance_improvement" to 0.08,
                "previous_quarter_bmi" to 26.8,
                "previous_quarter_compliance" to 0.7,
                "quarterly_bmi_difference" to -0.3,
                "quarterly_compliance_difference" to 0.08,
                "bmi_rolling_2quarters" to 26.65,
                "compliance_rolling_2quarters" to 0.74,
                "quarter" to 4,
                "health_trend" to "stable"
            )
        )
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repo.predictAllSyntheticResearch(payload)
                .onSuccess { res ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            mlSyntheticResult = res,
                            statusMessage = "Synthetic research ML diagnostic ran (clinical_use_allowed=${res.clinicalUseAllowed})."
                        )
                    }
                }
                .onFailure { err ->
                    _uiState.update { it.copy(isLoading = false, errorMessage = err.message) }
                }
        }
    }

    fun clearState() {
        _uiState.value = PatientCareUiState()
    }
}
