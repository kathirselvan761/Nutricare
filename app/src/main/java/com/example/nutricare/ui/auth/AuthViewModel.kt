package com.example.nutricare.ui.auth

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import kotlinx.coroutines.launch

class AuthViewModel(
    private var authRepository: AuthRepository? = null,
    private var sessionRepository: SessionRepository? = null,
    private var patientProfileRepository: PatientProfileRepository? = null
) : ViewModel() {

    fun configureRepositories(
        authRepository: AuthRepository,
        sessionRepository: SessionRepository,
        patientProfileRepository: PatientProfileRepository
    ) {
        if (this.authRepository == null) {
            this.authRepository = authRepository
        }
        if (this.sessionRepository == null) {
            this.sessionRepository = sessionRepository
        }
        if (this.patientProfileRepository == null) {
            this.patientProfileRepository = patientProfileRepository
        }
    }

    // Login State
    var loginEmail by mutableStateOf("")
    var loginPassword by mutableStateOf("")
    var loginLoading by mutableStateOf(false)
    var loginError by mutableStateOf<String?>(null)
    var loginSuccess by mutableStateOf(false)

    fun clearLoginTransientState() {
        loginPassword = ""
        loginError = null
    }

    // Signup State
    var signupFullName by mutableStateOf("")
    var signupEmail by mutableStateOf("")
    var signupPassword by mutableStateOf("")
    var signupConfirmPassword by mutableStateOf("")
    var signupLoading by mutableStateOf(false)
    var signupError by mutableStateOf<String?>(null)
    var signupSuccess by mutableStateOf(false)

    // Forgot Password State
    var forgotEmail by mutableStateOf("")
    var forgotLoading by mutableStateOf(false)
    var forgotMessage by mutableStateOf<String?>(null)
    var forgotError by mutableStateOf<String?>(null)

    // Profile Setup State
    var healthCondition by mutableStateOf("")
    var dietaryPreference by mutableStateOf("")
    var profileSetupLoading by mutableStateOf(false)
    var profileSetupSuccess by mutableStateOf(false)

    var sessionDisplayName by mutableStateOf<String?>(null)
        private set

    fun hasActiveSession(): Boolean =
        authRepository?.hasValidSession() ?: sessionRepository?.hasValidSession() ?: false

    fun login(onSuccess: () -> Unit) {
        if (loginEmail.isBlank() || loginPassword.isBlank()) {
            loginError = "Please fill in all fields"
            return
        }
        AuthFormValidator.validateEmail(loginEmail)?.let {
            loginError = it
            return
        }
        AuthFormValidator.validatePassword(loginPassword)?.let {
            loginError = it
            return
        }
        val repo = authRepository
        if (repo == null) {
            loginError = "Authentication client is not initialized."
            return
        }

        loginLoading = true
        loginError = null

        viewModelScope.launch {
            val result = repo.login(loginEmail.trim(), loginPassword)
            loginLoading = false
            if (result.isSuccess) {
                val auth = result.getOrNull()
                sessionDisplayName = auth?.profile?.fullName ?: auth?.profile?.email ?: loginEmail.trim()
                loginSuccess = true
                onSuccess()
            } else {
                loginError = result.exceptionOrNull()?.message ?: "Invalid email or password"
            }
        }
    }

    fun signup(onSuccess: () -> Unit) {
        if (signupFullName.isBlank() || signupEmail.isBlank() || signupPassword.isBlank() || signupConfirmPassword.isBlank()) {
            signupError = "Please fill in all fields"
            return
        }
        AuthFormValidator.validateFullName(signupFullName)?.let {
            signupError = it
            return
        }
        AuthFormValidator.validateEmail(signupEmail)?.let {
            signupError = it
            return
        }
        AuthFormValidator.validatePassword(signupPassword)?.let {
            signupError = it
            return
        }
        if (signupPassword != signupConfirmPassword) {
            signupError = "Passwords do not match"
            return
        }

        val repo = authRepository
        if (repo == null) {
            signupError = "Authentication client is not initialized."
            return
        }

        signupLoading = true
        signupError = null

        viewModelScope.launch {
            val result = repo.register(
                fullName = signupFullName.trim(),
                email = signupEmail.trim(),
                password = signupPassword
            )
            signupLoading = false
            if (result.isSuccess) {
                val auth = result.getOrNull()
                sessionDisplayName = auth?.profile?.fullName ?: signupFullName.trim()
                signupSuccess = true
                onSuccess()
            } else {
                signupError = result.exceptionOrNull()?.message ?: "Registration failed"
            }
        }
    }

    fun sendPasswordReset(onComplete: () -> Unit) {
        AuthFormValidator.validateEmail(forgotEmail)?.let {
            forgotError = it
            return
        }
        forgotError = null
        forgotMessage = "Password reset via email is not configured on the backend yet. Please contact support if locked out."
        onComplete()
    }

    fun savePatientProfile(onSuccess: () -> Unit) {
        profileSetupLoading = true
        viewModelScope.launch {
            profileSetupLoading = false
            profileSetupSuccess = true
            onSuccess()
        }
    }

    fun logout(onComplete: () -> Unit) {
        val repo = authRepository
        if (repo == null) {
            sessionRepository?.clearSession()
            sessionDisplayName = null
            loginSuccess = false
            signupSuccess = false
            onComplete()
            return
        }

        viewModelScope.launch {
            repo.logout()
            sessionDisplayName = null
            loginSuccess = false
            signupSuccess = false
            loginPassword = ""
            signupPassword = ""
            signupConfirmPassword = ""
            onComplete()
        }
    }
}
