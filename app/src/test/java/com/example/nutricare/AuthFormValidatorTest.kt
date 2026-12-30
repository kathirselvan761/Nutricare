package com.example.nutricare

import com.example.nutricare.ui.auth.AuthFormValidator
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class AuthFormValidatorTest {

    @Test
    fun emailValidation_acceptsValidEmails() {
        assertNull(AuthFormValidator.validateEmail("patient@gmail.com"))
        assertNull(AuthFormValidator.validateEmail("qa_mobile_02@nutricare.ai"))
        assertNull(AuthFormValidator.validateEmail("dr.kumar1@hospital.org"))
    }

    @Test
    fun emailValidation_rejectsMissingAtSymbol() {
        assertNotNull(AuthFormValidator.validateEmail("patientgmail.com"))
    }

    @Test
    fun emailValidation_rejectsOnlyNumbersBeforeAt() {
        assertNotNull(AuthFormValidator.validateEmail("123456@gmail.com"))
        assertNotNull(AuthFormValidator.validateEmail("9876543210@nutricare.ai"))
    }

    @Test
    fun emailValidation_rejectsNumbersAfterAt() {
        assertNotNull(AuthFormValidator.validateEmail("patient@gmail123.com"))
        assertNotNull(AuthFormValidator.validateEmail("patient@123.com"))
        assertNotNull(AuthFormValidator.validateEmail("patient@domain1.co.in"))
    }

    @Test
    fun fullNameValidation_rejectsNumbersInName() {
        assertNull(AuthFormValidator.validateFullName("Anand Kumar"))
        assertNull(AuthFormValidator.validateFullName("Dr. Priya Nair"))
        assertNotNull(AuthFormValidator.validateFullName("Anand123"))
        assertNotNull(AuthFormValidator.validateFullName("User 2"))
    }

    @Test
    fun passwordValidation_enforcesMin8Max12() {
        assertNotNull(AuthFormValidator.validatePassword("Pass123"))          // 7 chars
        assertNull(AuthFormValidator.validatePassword("Pass1234"))            // 8 chars
        assertNull(AuthFormValidator.validatePassword("QaMobile1234"))        // 12 chars
        assertNotNull(AuthFormValidator.validatePassword("Password12345"))  // 13 chars
    }
}
