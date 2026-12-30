package com.example.nutricare.ui.auth

object AuthFormValidator {

    private val LOCAL_PART_REGEX = Regex("^[A-Za-z0-9._+-]+$")
    private val DOMAIN_PART_REGEX = Regex("^[A-Za-z-]+(\\.[A-Za-z-]{2,})+$")

    fun validateEmail(rawEmail: String): String? {
        val email = rawEmail.trim()
        if (email.isBlank()) {
            return "Please enter your email address"
        }
        if (!email.contains("@")) {
            return "Email address must contain '@'"
        }
        val parts = email.split("@")
        if (parts.size != 2 || parts[0].isBlank() || parts[1].isBlank()) {
            return "Please enter a valid email address"
        }
        val local = parts[0]
        val domain = parts[1]

        if (local.all { it.isDigit() } || !local.any { it.isLetter() }) {
            return "Email before '@' cannot contain only numbers"
        }
        if (!LOCAL_PART_REGEX.matches(local)) {
            return "Email before '@' contains invalid characters"
        }
        if (domain.any { it.isDigit() }) {
            return "Numbers are not permitted after '@'"
        }
        if (!DOMAIN_PART_REGEX.matches(domain)) {
            return "Please enter a valid domain after '@' (e.g. gmail.com)"
        }
        return null
    }

    fun validatePassword(password: String): String? {
        if (password.isBlank()) {
            return "Please enter your password"
        }
        if (password.length < 8 || password.length > 12) {
            return "Password must be between 8 and 12 characters"
        }
        return null
    }

    fun validateFullName(rawName: String): String? {
        val name = rawName.trim()
        if (name.isBlank()) {
            return "Please enter your full name"
        }
        if (name.any { it.isDigit() }) {
            return "Numbers are not permitted in the name"
        }
        return null
    }
}
