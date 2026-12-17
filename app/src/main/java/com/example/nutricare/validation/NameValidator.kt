package com.example.nutricare.validation

data class NameValidationResult(
    val isValid: Boolean,
    val trimmedName: String,
    val errorMessage: String? = null
)

object NameValidator {
    const val MIN_LENGTH = 3
    const val MAX_LENGTH = 50

    fun validate(rawName: String, fieldLabel: String = "Name"): NameValidationResult {
        val trimmed = rawName.trim().replace(Regex("\\s+"), " ")
        if (trimmed.isEmpty()) {
            return NameValidationResult(
                isValid = false,
                trimmedName = "",
                errorMessage = "$fieldLabel is required."
            )
        }
        if (trimmed.any { it.isDigit() }) {
            return NameValidationResult(
                isValid = false,
                trimmedName = trimmed,
                errorMessage = "$fieldLabel must not contain numbers."
            )
        }
        if (trimmed.any { !it.isLetter() && it != ' ' }) {
            return NameValidationResult(
                isValid = false,
                trimmedName = trimmed,
                errorMessage = "$fieldLabel must contain only letters and spaces."
            )
        }
        if (trimmed.length < MIN_LENGTH) {
            return NameValidationResult(
                isValid = false,
                trimmedName = trimmed,
                errorMessage = "$fieldLabel must be at least $MIN_LENGTH characters."
            )
        }
        if (trimmed.length > MAX_LENGTH) {
            return NameValidationResult(
                isValid = false,
                trimmedName = trimmed,
                errorMessage = "$fieldLabel must be at most $MAX_LENGTH characters."
            )
        }
        return NameValidationResult(
            isValid = true,
            trimmedName = trimmed,
            errorMessage = null
        )
    }
}
