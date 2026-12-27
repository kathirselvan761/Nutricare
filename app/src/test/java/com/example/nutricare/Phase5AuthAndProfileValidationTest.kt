package com.example.nutricare

import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.ui.auth.AuthViewModel
import com.example.nutricare.ui.dashboard.DashboardViewModel
import com.example.nutricare.validation.EmailValidator
import com.example.nutricare.validation.PasswordValidator
import com.example.nutricare.validation.PhoneValidator
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class P5KeyValueStore : KeyValueStore {
    val data = mutableMapOf<String, String>()
    override fun getString(key: String): String? = data[key]
    override fun putString(key: String, value: String) {
        data[key] = value
    }
    override fun clear() {
        data.clear()
    }
}

private class P5TokenCipher : TokenCipher {
    override fun encrypt(plainText: String): String = "enc:${plainText.reversed()}"
    override fun decrypt(cipherText: String): String = cipherText.removePrefix("enc:").reversed()
}

@OptIn(ExperimentalCoroutinesApi::class)
class Phase5AuthAndProfileValidationTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    @Test
    fun emailValidator_rejectsAllPromptInvalidExamples_andAcceptsValidExamples() {
        val invalid = listOf(
            "111!@gmail.com",
            "kas@11111.com",
            "kakkd@dkfa",
            "test@",
            "@gmail.com",
            "testgmail.com",
            "test@@gmail.com",
            "test gmail@gmail.com",
            "test@gmail",
            "test@gmail.c",
            "",
            "test..user@gmail.com"
        )
        invalid.forEach { email ->
            assertFalse("Expected invalid: $email", EmailValidator.validate(email).isValid)
        }

        val valid = listOf(
            "test@gmail.com",
            "student123@yahoo.com",
            "user.name@outlook.com",
            "first_last@gmail.com",
            "person123@company.in",
            "  TEST@GMAIL.COM  "
        )
        valid.forEach { email ->
            val res = EmailValidator.validate(email)
            assertTrue("Expected valid: $email", res.isValid)
            assertEquals(email.trim().lowercase(), res.normalizedEmail)
        }
    }

    @Test
    fun phoneValidator_supportsIndianFormats_andRejectsInvalidNumbers() {
        val r1 = PhoneValidator.validateIndianMobile("9876543210", required = true)
        assertTrue(r1.isValid)
        assertEquals("+919876543210", r1.normalizedPhone)

        val r2 = PhoneValidator.validateIndianMobile("+919876543210", required = true)
        assertTrue(r2.isValid)
        assertEquals("+919876543210", r2.normalizedPhone)

        val r3 = PhoneValidator.validateIndianMobile("919876543210", required = true)
        assertTrue(r3.isValid)
        assertEquals("+919876543210", r3.normalizedPhone)

        listOf("12345", "98765", "987654321", "98765432101", "+911234567890", "98765abc10", "").forEach { bad ->
            assertFalse("Expected invalid phone: $bad", PhoneValidator.validateIndianMobile(bad, required = true).isValid)
        }
    }

    @Test
    fun authViewModel_blocksInvalidLoginAndSignupBeforeApiCalls() = runTest(testDispatcher) {
        val sessionManager = SessionManager(P5KeyValueStore(), P5TokenCipher())
        val api = RetrofitClient.createRetrofit(sessionManager, server.url("/").toString())
            .create(PatientApiService::class.java)
        val authVm = AuthViewModel(
            AuthRepository(sessionManager, api),
            SessionRepository(sessionManager, api),
            PatientProfileRepository(api)
        )

        authVm.loginEmail = "kas@11111.com"
        authVm.loginPassword = "ValidPass1!"
        authVm.login {}
        assertNotNull(authVm.loginEmailError)
        assertEquals(0, server.requestCount)

        authVm.signupFullName = "Valid Patient"
        authVm.signupEmail = "test@gmail.com"
        authVm.signupPassword = "weak"
        authVm.signupConfirmPassword = "weak"
        authVm.signup {}
        assertTrue(authVm.signupPasswordErrors.isNotEmpty())
        assertEquals(0, server.requestCount)
    }

    @Test
    fun dashboardViewModel_updatesPhone_andChangesPassword() = runTest(testDispatcher) {
        val sessionManager = SessionManager(P5KeyValueStore(), P5TokenCipher())
        sessionManager.saveSession("pat-1", "tok-1", role = "patient")

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path ?: ""
                return when {
                    path == "/api/patients/me/phone" && request.method == "PUT" -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "id": "pat-1",
                              "full_name": "Ananya Rao",
                              "email": "ananya@gmail.com",
                              "phone_number": "+919876543210",
                              "phone_verified": false,
                              "role": "patient",
                              "is_active": true
                            }
                            """.trimIndent()
                        )
                    path == "/api/auth/change-password" && request.method == "POST" -> MockResponse()
                        .setResponseCode(200)
                        .setBody("""{"message": "Password updated successfully."}""")
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val api = RetrofitClient.createRetrofit(sessionManager, server.url("/").toString())
            .create(PatientApiService::class.java)
        val vm = DashboardViewModel(
            SessionRepository(sessionManager, api),
            PatientProfileRepository(api)
        )

        // Invalid phone blocked before API
        vm.phoneInput = "+911234567890"
        vm.updatePhoneNumber()
        assertNotNull(vm.phoneError)
        assertEquals(0, server.requestCount)

        // Valid phone succeeds
        vm.phoneInput = "9876543210"
        vm.updatePhoneNumber()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isUpdatingPhone && vm.phoneSuccessMessage != null) return@repeat
            Thread.sleep(25)
        }
        assertEquals("+919876543210", vm.currentUserProfile?.phoneNumber)
        assertFalse(vm.currentUserProfile?.phoneVerified ?: true)
        assertTrue(vm.phoneSuccessMessage?.contains("updated") == true)

        // Same password blocked before API
        vm.currentPasswordInput = "ValidPass1!"
        vm.newPasswordInput = "ValidPass1!"
        vm.confirmNewPasswordInput = "ValidPass1!"
        vm.changePassword()
        assertTrue(vm.newPasswordErrors.isNotEmpty())

        // Valid password change succeeds
        vm.currentPasswordInput = "ValidPass1!"
        vm.newPasswordInput = "NewValid2@"
        vm.confirmNewPasswordInput = "NewValid2@"
        vm.changePassword()
        repeat(40) {
            advanceUntilIdle()
            if (!vm.isChangingPassword && vm.passwordSuccessMessage != null) return@repeat
            Thread.sleep(25)
        }
        assertTrue(vm.passwordSuccessMessage?.contains("Password updated") == true)
        assertEquals("", vm.currentPasswordInput)
        assertEquals("", vm.newPasswordInput)
    }
}
