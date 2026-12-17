package com.example.nutricare.validation

data class PasswordValidationResult(
    val isValid: Boolean,
    val errors: List<String> = emptyList()
) {
    val firstError: String? get() = errors.firstOrNull()
    val combinedMessage: String? get() = errors.takeIf { it.isNotEmpty() }?.joinToString("\n")
}

object PasswordValidator {
    const val MIN_LENGTH = 8
    const val MAX_LENGTH = 12

    fun validateNewPassword(password: String): PasswordValidationResult {
        if (password.isEmpty()) {
            return PasswordValidationResult(
                isValid = false,
                errors = listOf("Password is required.")
            )
        }

        val errors = mutableListOf<String>()
        if (password.length < MIN_LENGTH) {
            errors.add("Password must be at least $MIN_LENGTH characters.")
        }
        if (password.length > MAX_LENGTH) {
            errors.add("Password must be at most $MAX_LENGTH characters.")
        }
        if (password.any { it.isWhitespace() }) {
            errors.add("Password must not contain spaces or whitespace.")
        }
        if (password.none { it.isUpperCase() }) {
            errors.add("Password must include at least one uppercase letter.")
        }
        if (password.none { it.isLowerCase() }) {
            errors.add("Password must include at least one lowercase letter.")
        }
        if (password.none { it.isDigit() }) {
            errors.add("Password must include at least one number.")
        }
        if (password.none { !it.isLetterOrDigit() && !it.isWhitespace() }) {
            errors.add("Password must include at least one special character.")
        }

        return PasswordValidationResult(
            isValid = errors.isEmpty(),
            errors = errors
        )
    }

    fun validateConfirmPassword(password: String, confirmPassword: String): String? {
        if (confirmPassword.isEmpty()) {
            return "Confirm password is required."
        }
        if (password != confirmPassword) {
            return "Passwords do not match."
        }
        return null
    }

    fun validateLoginPassword(password: String): String? {
        if (password.isBlank()) {
            return "Password is required."
        }
        return null
    }
}
