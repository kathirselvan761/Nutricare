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

        if (trimmed.any { it.isWhitespace() }) {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Mobile number must not contain spaces."
            )
        }

        val digitsOnly = when {
            trimmed.startsWith("+91") -> {
                val rest = trimmed.substring(3)
                if (rest.contains("+") || rest.any { !it.isDigit() }) {
                    return PhoneValidationResult(
                        isValid = false,
                        normalizedPhone = trimmed,
                        errorMessage = "Mobile number format is invalid."
                    )
                }
                rest
            }
            trimmed.startsWith("+") -> {
                return PhoneValidationResult(
                    isValid = false,
                    normalizedPhone = trimmed,
                    errorMessage = "Only Indian (+91) 10-digit mobile numbers are supported."
                )
            }
            trimmed.any { !it.isDigit() } -> {
                return PhoneValidationResult(
                    isValid = false,
                    normalizedPhone = trimmed,
                    errorMessage = "Mobile number must contain digits only."
                )
            }
            trimmed.length == 12 && trimmed.startsWith("91") -> trimmed.substring(2)
            else -> trimmed
        }

        if (digitsOnly.length != 10) {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Mobile number must be a valid 10-digit Indian number (with optional +91)."
            )
        }

        if (digitsOnly[0] !in '6'..'9') {
            return PhoneValidationResult(
                isValid = false,
                normalizedPhone = trimmed,
                errorMessage = "Indian mobile number must start with 6, 7, 8, or 9."
            )
        }

        return PhoneValidationResult(
            isValid = true,
            normalizedPhone = "+91$digitsOnly",
            errorMessage = null
        )
    }
}
