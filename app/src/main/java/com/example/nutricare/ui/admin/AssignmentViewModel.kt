package com.example.nutricare.ui.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.AssignmentRepository
import com.example.nutricare.data.remote.AdminOverviewResponse
import com.example.nutricare.data.remote.AdminPatientListItem
import com.example.nutricare.data.remote.AssignmentDetailItem
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.data.remote.PatientAssignedDoctorItem
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AssignmentUiState(
    val overview: AdminOverviewResponse? = null,
    val patients: List<AdminPatientListItem> = emptyList(),
    val patientsTotal: Int = 0,
    val approvedDoctors: List<DoctorSummaryResponse> = emptyList(),
    val assignments: List<AssignmentDetailItem> = emptyList(),
    val assignmentsTotal: Int = 0,
    val myDoctors: List<PatientAssignedDoctorItem> = emptyList(),
    val selectedDoctorId: String? = null,
    val selectedPatientId: String? = null,
    val isLoading: Boolean = false,
    val isSubmitting: Boolean = false,
    val errorMessage: String? = null,
    val successMessage: String? = null
)

class AssignmentViewModel : ViewModel() {
    private var assignmentRepository: AssignmentRepository? = null
    private var adminRepository: AdminRepository? = null

    private val _uiState = MutableStateFlow(AssignmentUiState())
    val uiState: StateFlow<AssignmentUiState> = _uiState.asStateFlow()

    fun configure(assignmentRepository: AssignmentRepository, adminRepository: AdminRepository) {
        if (this.assignmentRepository == null) {
            this.assignmentRepository = assignmentRepository
        }
        if (this.adminRepository == null) {
            this.adminRepository = adminRepository
        }
    }

    fun loadOverviewAndDoctors() {
        val adminRepo = adminRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val ovRes = adminRepo.getOverview()
            val docsRes = adminRepo.getApprovedDoctors()
            _uiState.update {
                it.copy(
                    isLoading = false,
                    overview = ovRes.getOrNull() ?: it.overview,
                    approvedDoctors = docsRes.getOrNull() ?: it.approvedDoctors,
                    errorMessage = ovRes.exceptionOrNull()?.message ?: docsRes.exceptionOrNull()?.message
                )
            }
        }
    }

    fun loadPatients(search: String = "", filter: String = "all") {
        val repo = assignmentRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val res = repo.getPatients(search = search, filter = filter)
            if (res.isSuccess) {
                val body = res.getOrThrow()
                _uiState.update {
                    it.copy(isLoading = false, patients = body.items, patientsTotal = body.total)
                }
            } else {
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = res.exceptionOrNull()?.message ?: "Failed to load patients.")
                }
            }
        }
    }

    fun loadAssignments(status: String = "all", search: String = "", doctorId: String? = null) {
        val repo = assignmentRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val res = repo.getAssignments(status = status, search = search, doctorId = doctorId)
            if (res.isSuccess) {
                val body = res.getOrThrow()
                _uiState.update {
                    it.copy(isLoading = false, assignments = body.items, assignmentsTotal = body.total)
                }
            } else {
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = res.exceptionOrNull()?.message ?: "Failed to load assignments.")
                }
            }
        }
    }

    fun loadMyAssignedDoctors() {
        val repo = assignmentRepository ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val res = repo.getMyAssignedDoctors()
            if (res.isSuccess) {
                _uiState.update {
                    it.copy(isLoading = false, myDoctors = res.getOrThrow().doctors)
                }
            } else {
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = res.exceptionOrNull()?.message ?: "Failed to load assigned doctors.")
                }
            }
        }
    }

    fun preselectDoctor(doctorId: String?) {
        _uiState.update { it.copy(selectedDoctorId = doctorId) }
    }

    fun preselectPatient(patientId: String?) {
        _uiState.update { it.copy(selectedPatientId = patientId) }
    }

    fun assignPatient(doctorId: String, patientId: String, onSuccess: () -> Unit = {}) {
        val repo = assignmentRepository ?: return
        if (_uiState.value.isSubmitting) return
        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null, successMessage = null) }
            val res = repo.assignPatient(doctorId, patientId)
            if (res.isSuccess && res.getOrThrow().status == "active") {
                _uiState.update {
                    it.copy(isSubmitting = false, successMessage = "Patient assigned to doctor successfully.")
                }
                loadOverviewAndDoctors()
                loadPatients()
                loadAssignments()
                onSuccess()
            } else {
                _uiState.update {
                    it.copy(
                        isSubmitting = false,
                        errorMessage = res.exceptionOrNull()?.message ?: "Failed to assign patient."
                    )
                }
            }
        }
    }

    fun reassignPatient(assignmentId: String, newDoctorId: String, onSuccess: () -> Unit = {}) {
        val repo = assignmentRepository ?: return
        if (_uiState.value.isSubmitting) return
        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null, successMessage = null) }
            val res = repo.reassignPatient(assignmentId, newDoctorId)
            if (res.isSuccess) {
                _uiState.update {
                    it.copy(isSubmitting = false, successMessage = "Assignment reassigned successfully.")
                }
                loadOverviewAndDoctors()
                loadAssignments()
                loadPatients()
                onSuccess()
            } else {
                _uiState.update {
                    it.copy(isSubmitting = false, errorMessage = res.exceptionOrNull()?.message ?: "Reassignment failed.")
                }
            }
        }
    }

    fun unassignPatient(assignmentId: String, onSuccess: () -> Unit = {}) {
        val repo = assignmentRepository ?: return
        if (_uiState.value.isSubmitting) return
        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null, successMessage = null) }
            val res = repo.unassignPatient(assignmentId)
            if (res.isSuccess) {
                _uiState.update {
                    it.copy(isSubmitting = false, successMessage = "Assignment deactivated (history preserved).")
                }
                loadOverviewAndDoctors()
                loadAssignments()
                loadPatients()
                onSuccess()
            } else {
                _uiState.update {
                    it.copy(isSubmitting = false, errorMessage = res.exceptionOrNull()?.message ?: "Unassign failed.")
                }
            }
        }
    }

    fun clearMessages() {
        _uiState.update { it.copy(errorMessage = null, successMessage = null) }
    }
}
