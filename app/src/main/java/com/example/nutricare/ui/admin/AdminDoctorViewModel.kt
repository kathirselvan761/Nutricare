package com.example.nutricare.ui.admin

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AdminRepository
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

    var isLoading by mutableStateOf(false)
        private set
    var isApproving by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var approvalSuccessMessage by mutableStateOf<String?>(null)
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

    fun rejectDoctor(doctorId: String, onRejected: () -> Unit = {}) {
        val repo = adminRepository ?: return
        isApproving = true
        errorMessage = null
        approvalSuccessMessage = null

        viewModelScope.launch {
            val result = repo.rejectDoctor(doctorId)
            isApproving = false
            if (result.isSuccess) {
                val rejection = result.getOrThrow()
                val rejectedDoc = rejection.doctor
                selectedDoctor = rejectedDoc
                pendingDoctors = pendingDoctors.filterNot { it.doctorId == rejectedDoc.doctorId }
                approvedDoctors = approvedDoctors.filterNot { it.doctorId == rejectedDoc.doctorId }
                approvalSuccessMessage = rejection.message
                onRejected()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to reject doctor."
            }
        }
    }

    fun clearStatusMessages() {
        approvalSuccessMessage = null
        errorMessage = null
    }
}
