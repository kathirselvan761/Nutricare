package com.example.nutricare.ui.doctor

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.ui.auth.AuthFormValidator
import com.example.nutricare.data.remote.AssignedPatientDetailResponse
import com.example.nutricare.data.remote.AssignedPatientResponse
import com.example.nutricare.data.remote.DoctorPatientFoodAnalysisResponse
import com.example.nutricare.data.remote.DoctorReviewRequestDto
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.HealthSurveyResponse
import kotlinx.coroutines.Job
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
    var reviewQueue by mutableStateOf<List<DoctorReviewRequestDto>>(emptyList())
        private set
    var reviewHistory by mutableStateOf<List<DoctorReviewRequestDto>>(emptyList())
        private set
    var selectedPatientFoodAnalysis by mutableStateOf<DoctorPatientFoodAnalysisResponse?>(null)
        private set
    var reviewStatusMessage by mutableStateOf<String?>(null)
        private set
    var pendingApprovalEmail by mutableStateOf<String?>(null)
        private set

    private var dashboardJob: Job? = null

    fun clearLoginTransientState() {
        passwordInput = ""
        errorMessage = null
        pendingApprovalEmail = null
    }

    fun hasDoctorSession(): Boolean = doctorRepository?.hasDoctorSession() == true

    fun clearPendingApprovalState() {
        pendingApprovalEmail = null
        errorMessage = null
    }

    fun login(
        onSuccess: () -> Unit = {},
        onPendingApproval: (String?) -> Unit = {},
    ) {
        val trimmedEmail = emailInput.trim()
        if (trimmedEmail.isBlank() || passwordInput.isBlank()) {
            errorMessage = "Please enter both doctor email and password."
            return
        }
        AuthFormValidator.validateEmail(trimmedEmail)?.let {
            errorMessage = it
            return
        }
        AuthFormValidator.validatePassword(passwordInput)?.let {
            errorMessage = it
            return
        }
        val repo = doctorRepository
        if (repo == null) {
            errorMessage = "Doctor authentication client is not initialized."
            return
        }

        isLoading = true
        errorMessage = null
        pendingApprovalEmail = null

        viewModelScope.launch {
            val result = repo.loginDoctor(trimmedEmail, passwordInput)
            isLoading = false
            if (result.isSuccess) {
                doctorProfile = result.getOrNull()?.doctor
                passwordInput = ""
                pendingApprovalEmail = null
                onSuccess()
            } else {
                val ex = result.exceptionOrNull()
                if (ex is ApiException && ex.statusCode == 403) {
                    val msg = ex.message.orEmpty()
                    if (msg.contains("pending", ignoreCase = true) || msg.contains("awaiting", ignoreCase = true)) {
                        pendingApprovalEmail = trimmedEmail
                        errorMessage = msg
                        onPendingApproval(trimmedEmail)
                    } else {
                        pendingApprovalEmail = null
                        errorMessage = msg.ifBlank { "Access denied for Doctor Portal." }
                    }
                } else {
                    errorMessage = ex?.message ?: "Doctor login failed."
                }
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

        dashboardJob?.cancel()
        dashboardJob = viewModelScope.launch {
            val profileRes = repo.getMyProfile()
            if (profileRes.isFailure) {
                isLoading = false
                val ex = profileRes.exceptionOrNull()
                errorMessage = ex?.message ?: "Failed to load doctor profile."
                if (ex is ApiException && (ex.statusCode == 401 || ex.statusCode == 403)) {
                    repo.logoutDoctor()
                    doctorProfile = null
                    pendingApprovalEmail = null
                    onUnauthorized()
                }
                return@launch
            }
            doctorProfile = profileRes.getOrNull()
            if (!repo.hasDoctorSession()) {
                isLoading = false
                return@launch
            }

            val patientsRes = repo.getAssignedPatients()
            isLoading = false
            if (patientsRes.isSuccess) {
                assignedPatients = patientsRes.getOrNull() ?: emptyList()
            } else {
                errorMessage = patientsRes.exceptionOrNull()?.message
            }
            if (!repo.hasDoctorSession()) return@launch
            val revRes = repo.listDoctorReviews()
            if (revRes.isSuccess) {
                reviewQueue = (revRes.getOrNull() ?: emptyList()).filter {
                    it.decision == null && it.approvalState.equals("PENDING_DOCTOR_REVIEW", ignoreCase = true)
                }
            }
            if (!repo.hasDoctorSession()) return@launch
            val histRes = repo.listDoctorReviewHistory()
            if (histRes.isSuccess) {
                reviewHistory = histRes.getOrNull() ?: emptyList()
            }
        }
    }

    fun loadReviewQueue() {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null
        viewModelScope.launch {
            val queueRes = repo.listDoctorReviews()
            val histRes = repo.listDoctorReviewHistory()
            isLoading = false
            if (queueRes.isSuccess) {
                reviewQueue = (queueRes.getOrNull() ?: emptyList()).filter {
                    it.decision == null && it.approvalState.equals("PENDING_DOCTOR_REVIEW", ignoreCase = true)
                }
            } else {
                errorMessage = queueRes.exceptionOrNull()?.message
            }
            if (histRes.isSuccess) {
                reviewHistory = histRes.getOrNull() ?: emptyList()
            }
        }
    }

    fun loadPatientFoodAnalysis(patientId: String) {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null
        viewModelScope.launch {
            val res = repo.getPatientFoodAnalysis(patientId)
            isLoading = false
            if (res.isSuccess) {
                selectedPatientFoodAnalysis = res.getOrNull()
            } else {
                errorMessage = res.exceptionOrNull()?.message ?: "Failed to load patient food analysis."
            }
        }
    }

    fun generateRecommendationForPatient(patientId: String) {
        val repo = doctorRepository ?: return
        isLoading = true
        errorMessage = null
        reviewStatusMessage = null
        viewModelScope.launch {
            val res = repo.generatePatientRecommendation(patientId)
            if (res.isSuccess) {
                val created = res.getOrNull()
                reviewStatusMessage = "Model generated ${created?.actionCount ?: 0} food recommendations and ${created?.mealItemCount ?: 0} daily meal items. Review and approve below."
                val foodRes = repo.getPatientFoodAnalysis(patientId)
                if (foodRes.isSuccess) {
                    selectedPatientFoodAnalysis = foodRes.getOrNull()
                }
                loadReviewQueue()
            } else {
                isLoading = false
                errorMessage = res.exceptionOrNull()?.message ?: "Failed to run food recommendation model."
            }
        }
    }

    fun submitReviewDecision(
        reviewId: String,
        decision: String,
        clinicalNotes: String,
        modifications: List<String> = emptyList()
    ) {
        val repo = doctorRepository ?: return
        if (clinicalNotes.trim().length < 3) {
            errorMessage = "Please enter clinical review notes before submitting."
            return
        }
        isLoading = true
        errorMessage = null
        reviewStatusMessage = null
        viewModelScope.launch {
            val res = repo.submitReviewDecision(reviewId, decision, clinicalNotes.trim(), modifications)
            isLoading = false
            if (res.isSuccess) {
                val updated = res.getOrThrow()
                reviewQueue = reviewQueue.map { if (it.id == updated.id) updated else it }
                reviewHistory = listOf(updated) + reviewHistory.filterNot { it.id == updated.id }
                reviewStatusMessage = "Recorded decision '${decision}' (clinical_use_allowed=${updated.clinicalUseAllowed})."
            } else {
                errorMessage = res.exceptionOrNull()?.message ?: "Failed to record review decision."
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

    fun logout(onComplete: () -> Unit) {
        dashboardJob?.cancel()
        dashboardJob = null
        val repo = doctorRepository
        if (repo == null) {
            doctorProfile = null
            assignedPatients = emptyList()
            selectedPatientDetail = null
            selectedHealthSurvey = null
            selectedDietSurvey = null
            passwordInput = ""
            onComplete()
            return
        }

        viewModelScope.launch {
            repo.logoutDoctor()
            doctorProfile = null
            assignedPatients = emptyList()
            selectedPatientDetail = null
            selectedHealthSurvey = null
            selectedDietSurvey = null
            reviewQueue = emptyList()
            reviewHistory = emptyList()
            selectedPatientFoodAnalysis = null
            reviewStatusMessage = null
            pendingApprovalEmail = null
            passwordInput = ""
            errorMessage = null
            onComplete()
        }
    }
}
