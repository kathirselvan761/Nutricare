package com.example.nutricare.validation

data class PhoneValidationResult(
    val isValid: Boolean,
    val normalizedPhone: String?,
    val errorMessage: String? = null
)

object PhoneValidator {
    fun validateIndianMobile(rawPhone: String, required: Boolean): PhoneValidationResult {
        val trimmed = rawPhone.trim()
        if (trimmed.isEmpty()) {
            return if (required) {
                PhoneValidationResult(
                    isValid = false,
                    normalizedPhone = null,
                    errorMessage = "Mobile number is required."
                )
            } else {
                PhoneValidationResult(
                    isValid = true,
                    normalizedPhone = null,
                    errorMessage = null
                )
            }
        }

        if (trimmed.any { it.isLetter() }) {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Mobile number must not contain letters."
            )
        }

        if (trimmed.any { !it.isDigit() }) {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Mobile number must contain digits only."
            )
        }

        if (trimmed.length != 10) {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Mobile number must be exactly 10 digits."
            )
        }

        if (trimmed[0] !in '6'..'9') {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Indian mobile number must start with 6, 7, 8, or 9."
            )
        }

        return PhoneValidationResult(
            isValid = true,
            normalizedPhone = trimmed,
            errorMessage = null
        )
    }
}
