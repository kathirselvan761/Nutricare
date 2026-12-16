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
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.PatientFoodLogResponse
import com.example.nutricare.data.remote.PatientPreferenceResponse
import com.example.nutricare.data.remote.PatientQuarterlyHealthSnapshotResponse
import com.example.nutricare.data.remote.PatientWeeklyComplianceResponse
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.FoodPredictionHistoryItem
import com.example.nutricare.model.HealthSurveyResponse
import kotlinx.coroutines.launch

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

    fun hasDoctorSession(): Boolean = doctorRepository?.hasDoctorSession() == true

    fun login(onSuccess: () -> Unit) {
        val trimmedEmail = emailInput.trim()
        if (trimmedEmail.isBlank() || passwordInput.isBlank()) {
            errorMessage = "Please enter both doctor email and password."
            return
        }
        val repo = doctorRepository
        if (repo == null) {
            errorMessage = "Doctor authentication client is not initialized."
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.loginDoctor(trimmedEmail, passwordInput)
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
