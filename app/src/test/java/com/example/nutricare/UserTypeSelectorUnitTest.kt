package com.example.nutricare

import com.example.nutricare.ui.admin.AdminAuthViewModel
import com.example.nutricare.ui.auth.AuthViewModel
import com.example.nutricare.ui.auth.LoginUserType
import com.example.nutricare.ui.doctor.DoctorPortalViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class UserTypeSelectorUnitTest {

    @Test
    fun loginUserTypesMatchRequiredRoles() {
        assertEquals(listOf("PATIENT", "DOCTOR", "ADMIN"), LoginUserType.entries.map { it.sheetLabel })
        assertEquals("Patient", LoginUserType.PATIENT.displayLabel)
        assertEquals("Doctor", LoginUserType.DOCTOR.displayLabel)
        assertEquals("Admin", LoginUserType.ADMIN.displayLabel)
    }

    @Test
    fun switchingRoleClearsTransientPasswordsAndErrors() {
        val authVm = AuthViewModel().apply {
            loginEmail = "patient@nutricare.ai"
            loginPassword = "SecretPassword123"
            loginError = "Invalid email or password."
        }
        val doctorVm = DoctorPortalViewModel().apply {
            emailInput = "doctor@nutricare.ai"
            passwordInput = "DoctorPass123"
        }
        val adminVm = AdminAuthViewModel().apply {
            emailInput = "admin@nutricare.ai"
            passwordInput = "AdminPass123"
        }

        authVm.clearLoginTransientState()
        doctorVm.clearLoginTransientState()
        adminVm.clearLoginTransientState()

        assertEquals("", authVm.loginPassword)
        assertNull(authVm.loginError)
        assertEquals("", doctorVm.passwordInput)
        assertNull(doctorVm.errorMessage)
        assertEquals("", adminVm.passwordInput)
        assertNull(adminVm.errorMessage)
    }
}
