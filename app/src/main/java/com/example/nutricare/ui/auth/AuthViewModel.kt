package com.example.nutricare.ui.auth

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.validation.EmailValidator
import com.example.nutricare.validation.NameValidator
import com.example.nutricare.validation.PasswordValidator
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
    var loginEmailError by mutableStateOf<String?>(null)
    var loginPasswordError by mutableStateOf<String?>(null)
    var loginLoading by mutableStateOf(false)
    var loginError by mutableStateOf<String?>(null)
    var loginSuccess by mutableStateOf(false)

    // Signup State
    var signupFullName by mutableStateOf("")
    var signupEmail by mutableStateOf("")
    var signupPassword by mutableStateOf("")
    var signupConfirmPassword by mutableStateOf("")
    var signupNameError by mutableStateOf<String?>(null)
    var signupEmailError by mutableStateOf<String?>(null)
    var signupPasswordErrors by mutableStateOf<List<String>>(emptyList())
    var signupConfirmPasswordError by mutableStateOf<String?>(null)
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
    var profileSetupError by mutableStateOf<String?>(null)
    var profileSetupLoading by mutableStateOf(false)
    var profileSetupSuccess by mutableStateOf(false)

    var sessionDisplayName by mutableStateOf<String?>(null)
        private set

    fun hasActiveSession(): Boolean =
        authRepository?.hasValidSession() ?: sessionRepository?.hasValidSession() ?: false

    fun login(onSuccess: () -> Unit) {
        if (loginLoading) return
        val emailResult = EmailValidator.validate(loginEmail)
        val pwdError = PasswordValidator.validateLoginPassword(loginPassword)
        loginEmailError = emailResult.errorMessage
        loginPasswordError = pwdError

        if (!emailResult.isValid || pwdError != null) {
            loginError = emailResult.errorMessage ?: pwdError
            return
        }
        val repo = authRepository
        if (repo == null) {
            loginError = "Authentication client is not initialized."
            return
        }

        val normalizedEmail = emailResult.normalizedEmail
        loginEmail = normalizedEmail
        loginLoading = true
        loginError = null

        viewModelScope.launch {
            val result = repo.login(normalizedEmail, loginPassword)
            loginLoading = false
            if (result.isSuccess) {
                val auth = result.getOrNull()
                sessionDisplayName = auth?.profile?.fullName ?: auth?.profile?.email ?: normalizedEmail
                loginSuccess = true
                onSuccess()
            } else {
                loginError = result.exceptionOrNull()?.message ?: "Invalid email or password"
            }
        }
    }

    fun signup(onSuccess: () -> Unit) {
        if (signupLoading) return
        val nameResult = NameValidator.validate(signupFullName, "Full name")
        val emailResult = EmailValidator.validate(signupEmail)
        val pwdResult = PasswordValidator.validateNewPassword(signupPassword)
        val confirmError = PasswordValidator.validateConfirmPassword(signupPassword, signupConfirmPassword)

        signupNameError = nameResult.errorMessage
        signupEmailError = emailResult.errorMessage
        signupPasswordErrors = pwdResult.errors
        signupConfirmPasswordError = confirmError

        if (!nameResult.isValid || !emailResult.isValid || !pwdResult.isValid || confirmError != null) {
            signupError = nameResult.errorMessage
                ?: emailResult.errorMessage
                ?: pwdResult.firstError
                ?: confirmError
            return
        }

        val repo = authRepository
        if (repo == null) {
            signupError = "Authentication client is not initialized."
            return
        }

        val normalizedEmail = emailResult.normalizedEmail
        val cleanedName = nameResult.trimmedName
        signupFullName = cleanedName
        signupEmail = normalizedEmail
        signupLoading = true
        signupError = null

        viewModelScope.launch {
            val result = repo.register(
                fullName = cleanedName,
                email = normalizedEmail,
                password = signupPassword
            )
            signupLoading = false
            if (result.isSuccess) {
                val auth = result.getOrNull()
                sessionDisplayName = auth?.profile?.fullName ?: cleanedName
                signupSuccess = true
                onSuccess()
            } else {
                signupError = result.exceptionOrNull()?.message ?: "Registration failed"
            }
        }
    }

    fun sendPasswordReset(onComplete: () -> Unit) {
        if (forgotLoading) return
        val emailResult = EmailValidator.validate(forgotEmail)
        if (!emailResult.isValid) {
            forgotError = emailResult.errorMessage
            forgotMessage = null
            return
        }
        forgotEmail = emailResult.normalizedEmail
        forgotError = null
        forgotMessage = "Password reset via email is not configured on the backend yet. Please contact support if locked out."
        onComplete()
    }

    fun savePatientProfile(onSuccess: () -> Unit) {
        if (profileSetupLoading) return
        if (healthCondition.isBlank() && dietaryPreference.isBlank()) {
            profileSetupError = "Please enter at least one health condition/goal or dietary preference."
            return
        }
        profileSetupError = null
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
