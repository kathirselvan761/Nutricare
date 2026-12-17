package com.example.nutricare.ui.doctor

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.DoctorSummaryResponse
import com.example.nutricare.validation.EmailValidator
import com.example.nutricare.validation.FormValidator
import com.example.nutricare.validation.NameValidator
import com.example.nutricare.validation.PasswordValidator
import com.example.nutricare.validation.PhoneValidator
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

    var nameError by mutableStateOf<String?>(null)
    var emailError by mutableStateOf<String?>(null)
    var phoneError by mutableStateOf<String?>(null)
    var qualificationError by mutableStateOf<String?>(null)
    var specializationError by mutableStateOf<String?>(null)
    var licenseError by mutableStateOf<String?>(null)
    var passwordErrors by mutableStateOf<List<String>>(emptyList())
    var confirmPasswordError by mutableStateOf<String?>(null)

    var isLoading by mutableStateOf(false)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var registeredDoctor by mutableStateOf<DoctorSummaryResponse?>(null)
        private set
    var successMessage by mutableStateOf<String?>(null)
        private set

    fun registerDoctor(onSuccess: () -> Unit = {}) {
        if (isLoading) return
        errorMessage = null
        successMessage = null

        val nameRes = NameValidator.validate(fullName, "Full name")
        val emailRes = EmailValidator.validate(email)
        val phoneRes = PhoneValidator.validateIndianMobile(phoneNumber, required = false)
        val qualErr = FormValidator.validateRequiredText(qualification, "Qualification", minLength = 2, maxLength = 150)
        val specErr = FormValidator.validateRequiredText(specialization, "Specialization", minLength = 2, maxLength = 150)
        val licErr = FormValidator.validateRequiredText(licenseNumber, "Medical license number", minLength = 3, maxLength = 100)
        val pwdRes = PasswordValidator.validateNewPassword(password)
        val confirmErr = PasswordValidator.validateConfirmPassword(password, confirmPassword)

        nameError = nameRes.errorMessage
        emailError = emailRes.errorMessage
        phoneError = phoneRes.errorMessage
        qualificationError = qualErr
        specializationError = specErr
        licenseError = licErr
        passwordErrors = pwdRes.errors
        confirmPasswordError = confirmErr

        val firstErr = nameRes.errorMessage
            ?: emailRes.errorMessage
            ?: phoneRes.errorMessage
            ?: qualErr
            ?: specErr
            ?: licErr
            ?: pwdRes.firstError
            ?: confirmErr

        if (firstErr != null) {
            errorMessage = firstErr
            return
        }

        val repo = doctorRepository
        if (repo == null) {
            errorMessage = "Doctor registration client is not initialized."
            return
        }

        val cleanedName = nameRes.trimmedName
        val normalizedEmail = emailRes.normalizedEmail
        fullName = cleanedName
        email = normalizedEmail

        isLoading = true
        viewModelScope.launch {
            val result = repo.registerDoctor(
                DoctorRegisterRequest(
                    fullName = cleanedName,
                    email = normalizedEmail,
                    password = password,
                    phoneNumber = phoneRes.normalizedPhone,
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
        nameError = null
        emailError = null
        phoneError = null
        qualificationError = null
        specializationError = null
        licenseError = null
        passwordErrors = emptyList()
        confirmPasswordError = null
        errorMessage = null
        successMessage = null
        registeredDoctor = null
    }
}
