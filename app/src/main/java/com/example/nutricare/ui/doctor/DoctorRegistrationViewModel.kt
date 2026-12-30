package com.example.nutricare.ui.doctor

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.ui.auth.AuthFormValidator
import kotlinx.coroutines.launch

class DoctorRegistrationViewModel(
    private var doctorRepository: DoctorRepository? = null
) : ViewModel() {

    fun configureRepository(doctorRepository: DoctorRepository) {
        if (this.doctorRepository == null) {
            this.doctorRepository = doctorRepository
        }
    }

    var fullName by mutableStateOf("")
    var email by mutableStateOf("")
    var phoneNumber by mutableStateOf("")
    var qualification by mutableStateOf("")
    var specialization by mutableStateOf("")
    var licenseNumber by mutableStateOf("")
    var password by mutableStateOf("")
    var confirmPassword by mutableStateOf("")

    var isLoading by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var registeredDoctor by mutableStateOf<DoctorSummaryResponse?>(null)
        private set
    var successMessage by mutableStateOf<String?>(null)
        private set

    fun registerDoctor(onSuccess: () -> Unit = {}) {
        errorMessage = null
        successMessage = null

        if (fullName.isBlank() || email.isBlank() || qualification.isBlank() ||
            specialization.isBlank() || licenseNumber.isBlank() || password.isBlank() || confirmPassword.isBlank()
        ) {
            errorMessage = "Please fill in all required fields."
            return
        }
        AuthFormValidator.validateFullName(fullName)?.let {
            errorMessage = it
            return
        }
        AuthFormValidator.validateEmail(email)?.let {
            errorMessage = it
            return
        }
        AuthFormValidator.validatePassword(password)?.let {
            errorMessage = it
            return
        }
        if (password != confirmPassword) {
            errorMessage = "Passwords do not match."
            return
        }

        val repo = doctorRepository
        if (repo == null) {
            errorMessage = "Doctor registration client is not initialized."
            return
        }

        isLoading = true
        viewModelScope.launch {
            val result = repo.registerDoctor(
                DoctorRegisterRequest(
                    fullName = fullName.trim(),
                    email = email.trim(),
                    password = password,
                    phoneNumber = phoneNumber.trim().takeIf { it.isNotEmpty() },
                    qualification = qualification.trim(),
                    specialization = specialization.trim(),
                    licenseNumber = licenseNumber.trim()
                )
            )
            isLoading = false
            if (result.isSuccess) {
                val res = result.getOrThrow()
                registeredDoctor = res.doctor
                password = ""
                confirmPassword = ""
                successMessage = "Registration submitted! Your account is pending admin approval."
                onSuccess()
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Doctor registration failed."
            }
        }
    }

    fun resetForm() {
        fullName = ""
        email = ""
        phoneNumber = ""
        qualification = ""
        specialization = ""
        licenseNumber = ""
        password = ""
        confirmPassword = ""
        errorMessage = null
        successMessage = null
        registeredDoctor = null
    }
}
