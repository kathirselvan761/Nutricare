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
import com.example.nutricare.validation.EmailValidator
import com.example.nutricare.validation.FormValidator
import com.example.nutricare.validation.NameValidator
import com.example.nutricare.validation.PasswordValidator
import com.example.nutricare.validation.PhoneValidator
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class InputValidationUnitTest {

    // --- EmailValidator ---

    @Test
    fun email_validLowercase_accepted() {
        val res = EmailValidator.validate("mahi@gmail.com")
        assertTrue(res.isValid)
        assertEquals("mahi@gmail.com", res.normalizedEmail)
        assertNull(res.errorMessage)
    }

    @Test
    fun email_uppercase_normalizedToLowercase() {
        val res = EmailValidator.validate("MAHI@GMAIL.COM")
        assertTrue(res.isValid)
        assertEquals("mahi@gmail.com", res.normalizedEmail)
    }

    @Test
    fun email_invalidCases_rejected() {
        assertFalse(EmailValidator.validate("mahigmail.com").isValid)          // Missing @
        assertFalse(EmailValidator.validate("@gmail.com").isValid)             // Missing local part
        assertFalse(EmailValidator.validate("12345@gmail.com").isValid)        // Numbers-only local part
        assertFalse(EmailValidator.validate("mahi@gmail").isValid)             // Missing extension
        assertFalse(EmailValidator.validate("mahi@-gmail.com").isValid)        // Invalid domain
        assertFalse(EmailValidator.validate("mahi user@gmail.com").isValid)    // Spaces
        assertFalse(EmailValidator.validate("ma..hi@gmail.com").isValid)       // Consecutive dots
        assertFalse(EmailValidator.validate(".mahi@gmail.com").isValid)        // Leading dot
        assertFalse(EmailValidator.validate("mahi.@gmail.com").isValid)        // Trailing dot
    }

    // --- PasswordValidator ---

    @Test
    fun password_validLengths_8And12_accepted() {
        assertTrue(PasswordValidator.validateNewPassword("Abc1!xyz").isValid)      // 8 chars
        assertTrue(PasswordValidator.validateNewPassword("Abc1!xyz90@#").isValid)  // 12 chars
    }

    @Test
    fun password_invalidCases_rejectedWithSpecificErrors() {
        val tooShort = PasswordValidator.validateNewPassword("Ab1!xyz") // 7 chars
        assertFalse(tooShort.isValid)
        assertTrue(tooShort.errors.any { it.contains("at least 8") })

        val tooLong = PasswordValidator.validateNewPassword("Abc1!xyz90@#Q") // 13 chars
        assertFalse(tooLong.isValid)
        assertTrue(tooLong.errors.any { it.contains("at most 12") })

        val noUpper = PasswordValidator.validateNewPassword("abc1!xyz")
        assertFalse(noUpper.isValid)
        assertTrue(noUpper.errors.any { it.contains("uppercase") })

        val noLower = PasswordValidator.validateNewPassword("ABC1!XYZ")
        assertFalse(noLower.isValid)
        assertTrue(noLower.errors.any { it.contains("lowercase") })

        val noDigit = PasswordValidator.validateNewPassword("Abcd!xyz")
        assertFalse(noDigit.isValid)
        assertTrue(noDigit.errors.any { it.contains("number") })

        val noSpecial = PasswordValidator.validateNewPassword("Abcd1234")
        assertFalse(noSpecial.isValid)
        assertTrue(noSpecial.errors.any { it.contains("special") })

        val withSpace = PasswordValidator.validateNewPassword("Abc1! xy")
        assertFalse(withSpace.isValid)
        assertTrue(withSpace.errors.any { it.contains("whitespace") })
    }

    @Test
    fun password_loginAllowsLegacyCredentials_rejectsBlank() {
        assertNull(PasswordValidator.validateLoginPassword("legacy"))
        assertNotNull(PasswordValidator.validateLoginPassword("   "))
    }

    @Test
    fun confirmPassword_matchingAndMismatch() {
        assertNotNull(PasswordValidator.validateConfirmPassword("Abc1!xyz", ""))
        assertNotNull(PasswordValidator.validateConfirmPassword("Abc1!xyz", "Abc1!xyZ"))
        assertNull(PasswordValidator.validateConfirmPassword("Abc1!xyz", "Abc1!xyz"))
    }

    // --- PhoneValidator ---

    @Test
    fun phone_indianMobileValidation() {
        assertTrue(PhoneValidator.validateIndianMobile("9876543210", required = true).isValid)
        assertTrue(PhoneValidator.validateIndianMobile("6123456789", required = true).isValid)
        assertTrue(PhoneValidator.validateIndianMobile("+919876543210", required = true).isValid)
        assertTrue(PhoneValidator.validateIndianMobile("919876543210", required = true).isValid)
        assertTrue(PhoneValidator.validateIndianMobile("", required = false).isValid)

        assertFalse(PhoneValidator.validateIndianMobile("", required = true).isValid)
        assertFalse(PhoneValidator.validateIndianMobile("5876543210", required = true).isValid) // Invalid first digit
        assertFalse(PhoneValidator.validateIndianMobile("987654321", required = true).isValid)  // 9 digits
        assertFalse(PhoneValidator.validateIndianMobile("98765432101", required = true).isValid)// 11 digits
        assertFalse(PhoneValidator.validateIndianMobile("98765abc10", required = true).isValid) // Alphabets
        assertFalse(PhoneValidator.validateIndianMobile("+911234567890", required = true).isValid) // Invalid prefix after +91
    }

    // --- NameValidator ---

    @Test
    fun name_validationRules() {
        val valid = NameValidator.validate("  Asha   Menon  ")
        assertTrue(valid.isValid)
        assertEquals("Asha Menon", valid.trimmedName)

        assertFalse(NameValidator.validate("").isValid)
        assertFalse(NameValidator.validate("Ab").isValid)
        assertFalse(NameValidator.validate("A".repeat(51)).isValid)
        assertFalse(NameValidator.validate("Asha123").isValid)
        assertFalse(NameValidator.validate("Asha@Menon").isValid)
    }

    // --- Health & Diet Survey Validation ---

    @Test
    fun healthSurvey_validationAndBmiComputation() {
        val valid = FormValidator.validateHealthSurvey(
            ageInput = "30",
            genderInput = "Female",
            genderOptions = listOf("Male", "Female", "Other"),
            heightInput = "160",
            weightInput = "64",
            waistInput = "78",
            selectedDiseases = setOf("None"),
            diseaseDurationInput = "N/A",
            diseaseDurationOptions = listOf("N/A", "< 1 year"),
            activityLevelInput = "Moderately Active",
            activityLevelOptions = listOf("Sedentary", "Moderately Active"),
            smokingStatusInput = "Non-smoker",
            smokingStatusOptions = listOf("Non-smoker", "Current smoker")
        )
        assertTrue(valid.isValid)
        assertNotNull(valid.calculatedBmi)
        assertEquals(25.0, valid.calculatedBmi!!, 0.01)

        val invalid = FormValidator.validateHealthSurvey(
            ageInput = "0",
            genderInput = "Female",
            genderOptions = listOf("Male", "Female", "Other"),
            heightInput = "-10",
            weightInput = "64",
            waistInput = "10",
            selectedDiseases = emptySet(),
            diseaseDurationInput = "N/A",
            diseaseDurationOptions = listOf("N/A"),
            activityLevelInput = "Moderately Active",
            activityLevelOptions = listOf("Moderately Active"),
            smokingStatusInput = "Non-smoker",
            smokingStatusOptions = listOf("Non-smoker")
        )
        assertFalse(invalid.isValid)
        assertNull(invalid.calculatedBmi)
        assertTrue(invalid.fieldErrors.containsKey("age"))
        assertTrue(invalid.fieldErrors.containsKey("height"))
        assertTrue(invalid.fieldErrors.containsKey("waist"))
        assertTrue(invalid.fieldErrors.containsKey("diseases"))
    }

    @Test
    fun dietSurvey_validationRules() {
        val valid = FormValidator.validateDietSurvey(
            foodPreference = "Vegetarian",
            foodPreferenceOptions = listOf("Vegetarian", "Vegan"),
            mealsPerDayInput = "3",
            waterIntakeMlInput = "2500",
            foodConsumption = mapOf("Vegetables" to "Daily"),
            frequencyOptions = listOf("Daily", "Never")
        )
        assertTrue(valid.isValid)

        val invalid = FormValidator.validateDietSurvey(
            foodPreference = null,
            foodPreferenceOptions = listOf("Vegetarian", "Vegan"),
            mealsPerDayInput = "15",
            waterIntakeMlInput = "-5",
            foodConsumption = mapOf("Vegetables" to "Daily"),
            frequencyOptions = listOf("Daily", "Never")
        )
        assertFalse(invalid.isValid)
        assertTrue(invalid.fieldErrors.containsKey("foodPreference"))
        assertTrue(invalid.fieldErrors.containsKey("mealsPerDay"))
        assertTrue(invalid.fieldErrors.containsKey("waterIntake"))
    }

    @Test
    fun authViewModel_invalidSignup_doesNotCallApi_andPreservesEmail() {
        val server = MockWebServer()
        server.start()
        try {
            val store = object : KeyValueStore {
                val map = mutableMapOf<String, String>()
                override fun getString(key: String): String? = map[key]
                override fun putString(key: String, value: String) { map[key] = value }
                override fun clear() { map.clear() }
            }
            val cipher = object : TokenCipher {
                override fun encrypt(plainText: String): String = plainText
                override fun decrypt(cipherText: String): String = cipherText
            }
            val sm = SessionManager(store, cipher)
            val api = RetrofitClient.createRetrofit(sm, server.url("/").toString())
                .create(PatientApiService::class.java)
            val vm = AuthViewModel(
                authRepository = AuthRepository(sm, api),
                sessionRepository = SessionRepository(sm, api),
                patientProfileRepository = PatientProfileRepository(api)
            )

            // Invalid password ("abc") -> keeps email, sets password error, 0 network requests
            vm.signupFullName = "Mahi User"
            vm.signupEmail = "valid@gmail.com"
            vm.signupPassword = "abc"
            vm.signupConfirmPassword = "abc"
            var navigated = false
            vm.signup { navigated = true }
            assertEquals("valid@gmail.com", vm.signupEmail)
            assertTrue(vm.signupPasswordErrors.isNotEmpty())
            assertFalse(navigated)
            assertEquals(0, server.requestCount)

            // Mismatched confirm password -> 0 network requests
            vm.signupPassword = "Abcdef12!"
            vm.signupConfirmPassword = "Abcdef12?"
            vm.signup { navigated = true }
            assertNotNull(vm.signupConfirmPasswordError)
            assertFalse(navigated)
            assertEquals(0, server.requestCount)

            // Invalid email -> 0 network requests
            vm.signupEmail = "invalid-email"
            vm.signupConfirmPassword = "Abcdef12!"
            vm.signup { navigated = true }
            assertNotNull(vm.signupEmailError)
            assertFalse(navigated)
            assertEquals(0, server.requestCount)
        } finally {
            server.shutdown()
        }
    }
}
