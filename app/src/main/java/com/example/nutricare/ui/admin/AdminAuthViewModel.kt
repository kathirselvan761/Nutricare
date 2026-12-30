package com.example.nutricare.ui.admin

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.remote.AdminOverviewResponse
import com.example.nutricare.data.remote.AdminProfileResponse
import com.example.nutricare.ui.auth.AuthFormValidator
import kotlinx.coroutines.launch

class AdminAuthViewModel(
    private var adminRepository: AdminRepository? = null
) : ViewModel() {

    fun configureRepository(adminRepository: AdminRepository) {
        if (this.adminRepository == null) {
            this.adminRepository = adminRepository
        }
    }

    var emailInput by mutableStateOf("")
    var passwordInput by mutableStateOf("")
    var isLoading by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var adminProfile by mutableStateOf<AdminProfileResponse?>(null)
        private set
    var overview by mutableStateOf<AdminOverviewResponse?>(null)
        private set

    fun clearLoginTransientState() {
        passwordInput = ""
        errorMessage = null
    }

    fun hasAdminSession(): Boolean = adminRepository?.hasAdminSession() == true

    fun login(onSuccess: () -> Unit) {
        val trimmedEmail = emailInput.trim()
        if (trimmedEmail.isBlank() || passwordInput.isBlank()) {
            errorMessage = "Please enter both admin email and password."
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
        val repo = adminRepository
        if (repo == null) {
            errorMessage = "Admin authentication client is not initialized."
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val loginResult = repo.login(trimmedEmail, passwordInput)
            if (loginResult.isFailure) {
                isLoading = false
                errorMessage = loginResult.exceptionOrNull()?.message ?: "Admin login failed."
                return@launch
            }

            adminProfile = loginResult.getOrNull()?.profile
            passwordInput = ""

            val overviewResult = repo.getOverview()
            isLoading = false
            if (overviewResult.isSuccess) {
                overview = overviewResult.getOrNull()
            }
            onSuccess()
        }
    }

    fun loadVerifiedOverview(onUnauthorized: () -> Unit = {}) {
        val repo = adminRepository ?: return
        if (!repo.hasAdminSession()) {
            onUnauthorized()
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val profileRes = repo.getAdminProfile()
            if (profileRes.isFailure) {
                isLoading = false
                val ex = profileRes.exceptionOrNull()
                errorMessage = ex?.message ?: "Failed to verify admin session."
                if (ex is ApiException && (ex.statusCode == 401 || ex.statusCode == 403)) {
                    repo.logout()
                    onUnauthorized()
                }
                return@launch
            }
            adminProfile = profileRes.getOrNull()

            val overviewRes = repo.getOverview()
            isLoading = false
            if (overviewRes.isSuccess) {
                overview = overviewRes.getOrNull()
            } else {
                errorMessage = overviewRes.exceptionOrNull()?.message
            }
        }
    }

    fun logout(onComplete: () -> Unit) {
        val repo = adminRepository
        if (repo == null) {
            adminProfile = null
            overview = null
            passwordInput = ""
            onComplete()
            return
        }

        viewModelScope.launch {
            repo.logout()
            adminProfile = null
            overview = null
            passwordInput = ""
            errorMessage = null
            onComplete()
        }
    }
}
