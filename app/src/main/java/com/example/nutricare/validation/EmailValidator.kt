package com.example.nutricare.validation

data class EmailValidationResult(
    val isValid: Boolean,
    val normalizedEmail: String,
    val errorMessage: String? = null
)

object EmailValidator {
    private val LOCAL_PART_REGEX = Regex("^[a-z0-9._+-]+$")
    private val DOMAIN_LABEL_REGEX = Regex("^[a-z0-9-]+$")
    private val TLD_REGEX = Regex("^[a-z]{2,}$")

    fun validate(rawEmail: String): EmailValidationResult {
        val trimmed = rawEmail.trim()
        if (trimmed.isEmpty()) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = "",
                errorMessage = "Email address is required."
            )
        }

        if (trimmed.any { it.isWhitespace() }) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = trimmed.lowercase(),
                errorMessage = "Email address must not contain spaces."
            )
        }

        val normalized = trimmed.lowercase()
        val atCount = normalized.count { it == '@' }
        if (atCount != 1) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email address must contain exactly one @ symbol."
            )
        }

        val atIndex = normalized.indexOf('@')
        val localPart = normalized.substring(0, atIndex)
        val domainPart = normalized.substring(atIndex + 1)

        if (localPart.isEmpty()) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email username before @ cannot be empty."
            )
        }

        if (localPart.startsWith(".") || localPart.endsWith(".")) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email username cannot start or end with a dot."
            )
        }

        if (localPart.contains("..") || domainPart.contains("..")) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email address cannot contain consecutive dots."
            )
        }

        if (!localPart.any { it in 'a'..'z' }) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email username must contain at least one letter."
            )
        }

        if (!LOCAL_PART_REGEX.matches(localPart)) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email username contains invalid characters."
            )
        }

        if (domainPart.isEmpty() || !domainPart.contains(".")) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email domain must include a valid extension (e.g., .com)."
            )
        }

        if (domainPart.startsWith(".") || domainPart.endsWith(".")) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email domain cannot start or end with a dot."
            )
        }

        val labels = domainPart.split(".")
        if (labels.any { it.isEmpty() || !DOMAIN_LABEL_REGEX.matches(it) || it.startsWith("-") || it.endsWith("-") }) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email domain format is invalid."
            )
        }

        if (labels.size < 2 || labels[labels.size - 2].none { it in 'a'..'z' }) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email domain format is invalid."
            )
        }

        val tld = labels.last()
        if (!TLD_REGEX.matches(tld)) {
            return EmailValidationResult(
                isValid = false,
                normalizedEmail = normalized,
                errorMessage = "Email domain extension must contain at least 2 letters."
            )
        }

        return EmailValidationResult(
            isValid = true,
            normalizedEmail = normalized,
            errorMessage = null
        )
    }
}
