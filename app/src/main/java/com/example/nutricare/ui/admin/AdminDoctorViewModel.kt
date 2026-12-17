package com.example.nutricare.ui.admin

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.remote.AdminPatientResponse
import com.example.nutricare.data.remote.DoctorSummaryResponse
import kotlinx.coroutines.launch

class AdminDoctorViewModel(
    private var adminRepository: AdminRepository? = null
) : ViewModel() {

    fun configureRepository(adminRepository: AdminRepository) {
        if (this.adminRepository == null) {
            this.adminRepository = adminRepository
        }
    }

    var pendingDoctors by mutableStateOf<List<DoctorSummaryResponse>>(emptyList())
        private set
    var approvedDoctors by mutableStateOf<List<DoctorSummaryResponse>>(emptyList())
        private set
    var selectedDoctor by mutableStateOf<DoctorSummaryResponse?>(null)
        private set
    var registeredPatients by mutableStateOf<List<AdminPatientResponse>>(emptyList())
        private set
    var selectedPatient by mutableStateOf<AdminPatientResponse?>(null)
        private set

    var isLoading by mutableStateOf(false)
        private set
    var isApproving by mutableStateOf(false)
        private set
    var isAssigning by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var approvalSuccessMessage by mutableStateOf<String?>(null)
        private set
    var assignmentSuccessMessage by mutableStateOf<String?>(null)
        private set

    fun loadPendingDoctors() {
        val repo = adminRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.getPendingDoctors()
            isLoading = false
            if (result.isSuccess) {
                pendingDoctors = result.getOrNull() ?: emptyList()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load pending doctors."
            }
        }
    }

    fun loadApprovedDoctors() {
        val repo = adminRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.getApprovedDoctors()
            isLoading = false
            if (result.isSuccess) {
                approvedDoctors = result.getOrNull() ?: emptyList()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load approved doctors."
            }
        }
    }

    fun loadDoctorDetails(doctorId: String) {
        val repo = adminRepository ?: return
        isLoading = true
        errorMessage = null
        approvalSuccessMessage = null

        viewModelScope.launch {
            val result = repo.getDoctorDetails(doctorId)
            isLoading = false
            if (result.isSuccess) {
                selectedDoctor = result.getOrNull()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load doctor details."
            }
        }
    }

    fun selectDoctor(doctor: DoctorSummaryResponse) {
        selectedDoctor = doctor
        approvalSuccessMessage = null
        errorMessage = null
    }

    fun approveDoctor(doctorId: String, onApproved: () -> Unit = {}) {
        val repo = adminRepository ?: return
        isApproving = true
        errorMessage = null
        approvalSuccessMessage = null

        viewModelScope.launch {
            val result = repo.approveDoctor(doctorId)
            isApproving = false
            if (result.isSuccess) {
                val approval = result.getOrThrow()
                val approvedDoc = approval.doctor
                selectedDoctor = approvedDoc
                pendingDoctors = pendingDoctors.filterNot { it.doctorId == approvedDoc.doctorId }
                if (approvedDoctors.none { it.doctorId == approvedDoc.doctorId }) {
                    approvedDoctors = listOf(approvedDoc) + approvedDoctors
                }
                approvalSuccessMessage = approval.message
                onApproved()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to approve doctor."
            }
        }
    }

    fun rejectDoctor(doctorId: String, reason: String, onRejected: () -> Unit = {}) {
        val trimmedReason = reason.trim()
        if (trimmedReason.length < 3) {
            errorMessage = "Please enter a rejection reason (at least 3 characters)."
            return
        }
        val repo = adminRepository ?: return
        isApproving = true
        errorMessage = null
        approvalSuccessMessage = null

        viewModelScope.launch {
            val result = repo.rejectDoctor(doctorId, trimmedReason)
            isApproving = false
            if (result.isSuccess) {
                val res = result.getOrThrow()
                selectedDoctor = res.doctor
                pendingDoctors = pendingDoctors.filterNot { it.doctorId == res.doctor.doctorId }
                approvedDoctors = approvedDoctors.filterNot { it.doctorId == res.doctor.doctorId }
                approvalSuccessMessage = res.message
                onRejected()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to reject doctor."
            }
        }
    }

    fun clearStatusMessages() {
        approvalSuccessMessage = null
        assignmentSuccessMessage = null
        errorMessage = null
    }

    fun loadRegisteredPatients() {
        val repo = adminRepository ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.getRegisteredPatients()
            isLoading = false
            if (result.isSuccess) {
                registeredPatients = result.getOrNull() ?: emptyList()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load registered patients."
            }
        }
    }

    fun selectPatient(patient: AdminPatientResponse) {
        selectedPatient = patient
        assignmentSuccessMessage = null
        errorMessage = null
    }

    fun loadPatientDetails(patientId: String) {
        val repo = adminRepository ?: return
        isLoading = true
        errorMessage = null
        assignmentSuccessMessage = null

        viewModelScope.launch {
            val result = repo.getRegisteredPatientDetails(patientId)
            isLoading = false
            if (result.isSuccess) {
                selectedPatient = result.getOrNull()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to load patient details."
            }
        }
    }

    fun assignDoctorToPatient(patientId: String, doctorId: String) {
        val repo = adminRepository ?: return
        isAssigning = true
        errorMessage = null
        assignmentSuccessMessage = null

        viewModelScope.launch {
            val result = repo.assignDoctorToPatient(patientId, doctorId)
            isAssigning = false
            if (result.isSuccess) {
                val resp = result.getOrThrow()
                selectedPatient = resp.patient
                registeredPatients = registeredPatients.map {
                    if (it.patientId == resp.patient.patientId) resp.patient else it
                }
                assignmentSuccessMessage = resp.message
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to assign doctor."
            }
        }
    }
}
