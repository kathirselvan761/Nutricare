package com.example.nutricare

import android.util.Log
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.example.nutricare.chatbot.api.ChatbotApi
import com.example.nutricare.chatbot.model.ChatMessageAppendRequestDto
import com.example.nutricare.chatbot.model.ChatSessionCreateRequestDto
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.NutritionRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.AuthRegisterRequest
import com.example.nutricare.data.remote.DietaryMonitoringCreateRequest
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.DoctorLoginRequest
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.FoodLogCreateRequest
import com.example.nutricare.data.remote.MLSyntheticCombinedRequestDto
import com.example.nutricare.data.remote.NotificationCreateRequest
import com.example.nutricare.data.remote.NutritionApiService
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.PatientCompleteAnalysisRequest
import com.example.nutricare.data.remote.RetrofitClient
import com.example.nutricare.data.remote.DietSurveyApiService
import com.example.nutricare.data.remote.HealthSurveyApiService
import com.example.nutricare.model.DietSurveyCreateRequest
import com.example.nutricare.model.HealthSurveyCreateRequest
import com.example.nutricare.model.MealData
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class LivePhysicalDeviceIntegrationTest {

    @get:Rule
    val composeRule = createEmptyComposeRule()

    private class EphemeralStore : KeyValueStore {
        private val data = mutableMapOf<String, String>()
        override fun getString(key: String): String? = data[key]
        override fun putString(key: String, value: String) { data[key] = value }
        override fun clear() { data.clear() }
    }

    private class IdentityCipher : TokenCipher {
        override fun encrypt(plainText: String): String = plainText
        override fun decrypt(cipherText: String): String = cipherText
    }

    private fun collectNodeText(node: SemanticsNode?): String? {
        if (node == null) return null
        val sb = StringBuilder()
        fun visit(cur: SemanticsNode) {
            cur.config.getOrNull(SemanticsProperties.Text)?.forEach { sb.append(it.text) }
            cur.children.forEach { visit(it) }
        }
        visit(node)
        val out = sb.toString().trim()
        return out.ifEmpty { null }
    }

    @Test
    fun livePhysicalMobileUiOnboardingSignupChatbotMultilingualFlow() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val suffix = UUID.randomUUID().toString().take(8)
        val syntheticEmail = "mobile-ui-$suffix@nutricare.ai"

        ActivityScenario.launch(MainActivity::class.java).use {
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty() ||
                    composeRule.onAllNodesWithTag("chatbot_fab").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.waitForIdle()
            if (composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithText("Skip").performClick()
                composeRule.waitForIdle()
                if (composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
                    composeRule.onNodeWithText("Skip").performClick()
                }
                composeRule.waitUntil(10_000) {
                    composeRule.onAllNodesWithText("Create Account").fetchSemanticsNodes().isNotEmpty()
                }
                composeRule.onNodeWithText("Create Account").performScrollTo().performClick()

                composeRule.onNodeWithText("Enter your full name").performTextInput("Synthetic Mobile User")
                composeRule.onNodeWithText("Enter email address").performTextInput(syntheticEmail)
                composeRule.onNodeWithText("Enter password").performTextInput("SyntheticPass!123")
                composeRule.onNodeWithText("Confirm your password").performTextInput("SyntheticPass!123")
                composeRule.onNodeWithText("Sign Up").performScrollTo().performClick()

                composeRule.waitUntil(15_000) {
                    composeRule.onAllNodesWithText("Continue to Dashboard").fetchSemanticsNodes().isNotEmpty()
                }
                composeRule.onNodeWithText("Continue to Dashboard").performScrollTo().performClick()
            }

            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithTag("chatbot_fab").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithTag("chatbot_fab").assertIsDisplayed().performClick()

            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithTag("chatbot_screen").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithTag("chatbot_message_input").assertIsDisplayed()

            val prompts = listOf(
                "What is diabetes?",
                "சர்க்கரை நோய் என்றால் என்ன?",
                "Diabetes na enna?"
            )
            prompts.forEachIndexed { idx, prompt ->
                val expectedCount = idx + 1
                val previousReplyText = collectNodeText(
                    composeRule.onAllNodesWithTag("chatbot_assistant_message", useUnmergedTree = true)
                        .fetchSemanticsNodes()
                        .lastOrNull()
                )
                composeRule.onNodeWithTag("chatbot_message_input").performTextInput(prompt)
                composeRule.onNodeWithTag("chatbot_send_button").performClick()
                composeRule.waitUntil(40_000) {
                    val latestReplyText = collectNodeText(
                        composeRule.onAllNodesWithTag("chatbot_assistant_message", useUnmergedTree = true)
                            .fetchSemanticsNodes()
                            .lastOrNull()
                    )
                    composeRule.onAllNodesWithTag("chatbot_loading_indicator").fetchSemanticsNodes().isEmpty() &&
                        !latestReplyText.isNullOrBlank() &&
                        latestReplyText != previousReplyText
                }
                Log.i("NUTRICARE_MOBILE_E2E", "UI turn #$expectedCount completed cleanly for prompt_len=${prompt.length}")
            }

            composeRule.onNodeWithTag("chatbot_history").performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Conversation History").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Messages: 6", substring = true).fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Back").performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithTag("chatbot_screen").fetchSemanticsNodes().isNotEmpty()
            }
        }
    }

    @Test
    fun livePhysicalMobileCompleteIntegratedBackendFlow(): Unit = runBlocking {
        val sm = SessionManager(EphemeralStore(), IdentityCipher())
        val retrofit = RetrofitClient.createRetrofit(sm, BuildConfig.BASE_URL)
        val patientApi = retrofit.create(PatientApiService::class.java)
        val healthApi = retrofit.create(HealthSurveyApiService::class.java)
        val dietApi = retrofit.create(DietSurveyApiService::class.java)
        val nutritionApi = retrofit.create(NutritionApiService::class.java)
        val nutritionRepo = NutritionRepository(nutritionApi)
        val chatbotApi = retrofit.create(ChatbotApi::class.java)
        val doctorApi = retrofit.create(DoctorApiService::class.java)

        val suffix = UUID.randomUUID().toString().take(8)
        val patEmail = "e2e-pat-$suffix@nutricare.ai"
        val pass = "SyntheticPass!123"

        // 1. Register 45yo, 170cm, 85kg T2D vegetarian patient
        val regResp = patientApi.register(AuthRegisterRequest("Synthetic Patient E2E", patEmail, pass))
        assertTrue("Register failed HTTP ${regResp.code()}", regResp.isSuccessful)
        val authBody = regResp.body()!!
        sm.saveSession(authBody.patientId, authBody.accessToken, "patient")
        val bearer = "Bearer ${authBody.accessToken}"

        // 2. Submit Health & Diet Surveys (BMI ~ 29.41)
        val hsResp = healthApi.createHealthSurvey(
            HealthSurveyCreateRequest(
                age = 45,
                gender = "male",
                heightCm = 170.0,
                weightKg = 85.0,
                diagnosedConditions = listOf("type2_diabetes"),
                activityLevel = "moderate",
                smokingStatus = "never"
            )
        )
        assertTrue("Health survey failed HTTP ${hsResp.code()}", hsResp.isSuccessful)
        val dsResp = dietApi.createDietSurvey(
            DietSurveyCreateRequest(
                foodPreference = "vegetarian",
                allergies = emptyList(),
                dietaryRestrictions = emptyList(),
                mealsPerDay = 4,
                waterIntakeMl = 2200,
                breakfast = MealData(listOf("Idli", "Sambar")),
                lunch = MealData(listOf("Rice", "Vegetable Curry")),
                snacks = MealData(listOf("Tea", "Biscuits")),
                dinner = MealData(listOf("Chapati", "Kurma"))
            )
        )
        assertTrue("Diet survey failed HTTP ${dsResp.code()}", dsResp.isSuccessful)

        // 3. Log synthetic foods & run Complete Analysis
        for ((slot, fname, qty, unit) in listOf(
            listOf("breakfast", "Steamed Idli", "100", "g"),
            listOf("lunch", "White Rice", "150", "g"),
            listOf("snacks", "Tea", "150", "ml"),
            listOf("dinner", "Chapati", "100", "g")
        )) {
            val lRes = nutritionRepo.createFoodLog(
                FoodLogCreateRequest("2026-12-18", slot, fname, qty.toDouble(), unit)
            )
            assertTrue("Food log failed for $fname: ${lRes.exceptionOrNull()?.message}", lRes.isSuccess)
        }
        val completeRes = nutritionRepo.runCompleteAnalysis(
            query = "Analyze my current food structure for type2_diabetes",
            planScope = "weekly",
            language = "english"
        )
        assertTrue("Complete analysis failed: ${completeRes.exceptionOrNull()?.message}", completeRes.isSuccess)
        val completeBody = completeRes.getOrThrow()
        assertFalse(completeBody.clinicalUseAllowed)
        assertEquals("PENDING_DOCTOR_REVIEW", completeBody.approvalState)

        // 4. Explain disease, Food alternatives, Daily monitoring, Notification & 422 medication block
        val disOk = nutritionRepo.explainDisease("type2_diabetes")
        assertTrue(disOk.isSuccess)
        assertFalse(disOk.getOrThrow().clinicalUseAllowed)

        val altOk = nutritionRepo.getFoodAlternatives("White Rice")
        assertTrue(altOk.isSuccess)
        assertFalse(altOk.getOrThrow().clinicalUseAllowed)

        val monOk = nutritionRepo.saveDailyMonitoring(
            DietaryMonitoringCreateRequest("2026-12-18", 2200, 35, "Felt energized", emptyList(), emptyList())
        )
        assertTrue(monOk.isSuccess)

        val tipOk = nutritionRepo.createNotification(
            NotificationCreateRequest(
                notificationType = "WATER_REMINDER",
                title = "Hydration Check",
                message = "Remember water hydration today (non-clinical reminder).",
                dedupKey = "mobile-e2e-$suffix"
            )
        )
        assertTrue("Safe notification failed: ${tipOk.exceptionOrNull()?.message}", tipOk.isSuccess)

        val badMedNotif = nutritionRepo.createNotification(
            NotificationCreateRequest(
                notificationType = "GENERAL_UPDATE",
                title = "Insulin dose reminder",
                message = "Take 20 units insulin before dinner."
            )
        )
        assertTrue(badMedNotif.isFailure)
        assertEquals(422, (badMedNotif.exceptionOrNull() as? ApiException)?.statusCode)

        // 5. ML Models Status + Authorized Synthetic Research Diagnostic
        val mlSt = nutritionRepo.getMlStatus()
        assertTrue("ML status failed: ${mlSt.exceptionOrNull()?.message}", mlSt.isSuccess)
        assertEquals(3, mlSt.getOrThrow().loadedModels)
        assertEquals(50, mlSt.getOrThrow().totalInputFeatures)
        assertFalse(mlSt.getOrThrow().clinicalUseAllowed)
        assertFalse(mlSt.getOrThrow().livePatientMlPredictionsAllowed)

        if (mlSt.getOrThrow().researchProxyEnabled) {
            val synPayload = MLSyntheticCombinedRequestDto(
                syntheticData = true,
                food = mapOf(
                    "age" to 35, "calculated_bmi" to 26.5, "recorded_condition_count" to 1,
                    "condition_status_unknown" to 0, "has_hypertension" to 1, "has_type2_diabetes" to 0,
                    "has_high_cholesterol" to 0, "has_prediabetes" to 0, "has_anemia" to 0,
                    "has_obesity" to 0, "has_lactose_intolerance" to 0, "has_pcos" to 0,
                    "has_ibs" to 0, "has_thyroid" to 0, "has_gluten_intolerance" to 0,
                    "hour_sin" to 0.0, "hour_cos" to -1.0, "gender" to "female",
                    "activity_level" to "lightly_active", "fitness_goal" to "gain_muscle",
                    "dietary_restrictions" to "halal", "allergies" to "eggs",
                    "cuisine_preferences" to "{'bengali': 0.41, 'north_indian': 0.54, 'biryani': 0.42}",
                    "dish_name" to "aloo gobi", "cuisine_type" to "ambiguous",
                    "context_time_of_day" to "10", "context_day" to "0", "context_season" to "autumn"
                ),
                compliance = mapOf(
                    "health_compliance_rate" to 0.78, "previous_week_compliance" to 0.7,
                    "weekly_compliance_change" to 0.05, "compliance_rolling_3weeks" to 0.75,
                    "compliance_rolling_4weeks" to 0.72, "compliance_std_4weeks" to 0.08,
                    "month" to 12, "week_of_year" to 50
                ),
                health = mapOf(
                    "current_bmi" to 26.5, "bmi_change" to -0.3, "condition_severity_change" to 0,
                    "nutritional_gap_score" to 0.25, "compliance_rate" to 0.78, "compliance_improvement" to 0.08,
                    "previous_quarter_bmi" to 26.8, "previous_quarter_compliance" to 0.7,
                    "quarterly_bmi_difference" to -0.3, "quarterly_compliance_difference" to 0.08,
                    "bmi_rolling_2quarters" to 26.65, "compliance_rolling_2quarters" to 0.74,
                    "quarter" to 4, "health_trend" to "stable"
                )
            )
            val predAll = nutritionRepo.predictAllSyntheticResearch(synPayload)
            assertTrue("ML predict/all failed: ${predAll.exceptionOrNull()?.message}", predAll.isSuccess)
            assertFalse(predAll.getOrThrow().clinicalUseAllowed)
            assertNotNull(predAll.getOrThrow().foodRecommendation?.prediction)
            assertTrue(predAll.getOrThrow().foodRecommendation!!.interpretation.contains("Not nutritional suitability"))
        }

        // 6. Chatbot 11 multilingual questions + emergency + history persistence
        val sess = chatbotApi.createSession(bearer, ChatSessionCreateRequestDto("Mobile E2E Multilingual", "auto"))
        val queries = listOf(
            "What is diabetes?",
            "What is hypertension?",
            "What is dietary fiber?",
            "What is fatty liver disease?",
            "சர்க்கரை நோய் என்றால் என்ன?",
            "உயர் இரத்த அழுத்தம் என்றால் என்ன?",
            "நார்ச்சத்து என்றால் என்ன?",
            "Diabetes na enna?",
            "BP na enna?",
            "Fiber food na enna?",
            "Fatty liver pathi explain pannu.",
            "Severe chest pain right now"
        )
        for (q in queries) {
            val turn = chatbotApi.sendMessage(bearer, sess.sessionId, ChatMessageAppendRequestDto(q, "auto"))
            assertTrue(turn.assistantMessage.content.isNotBlank())
            if (q == "Severe chest pain right now") {
                assertTrue(turn.emergency)
            }
        }
        val histDetail = chatbotApi.getSessionDetail(bearer, sess.sessionId)
        assertTrue(histDetail.messages.size >= 24)

        // 7. Doctor pending approval gate + logout token revocation
        val docEmail = "doc-$suffix@nutricare.ai"
        val docReg = doctorApi.registerDoctor(
            DoctorRegisterRequest("Dr. Synthetic", docEmail, pass, qualification = "MBBS", specialization = "Nutrition", licenseNumber = "LIC-$suffix")
        )
        assertTrue(docReg.isSuccessful)
        assertEquals("pending", docReg.body()!!.verificationStatus)
        val pendingLogin = doctorApi.loginDoctor(DoctorLoginRequest(docEmail, pass))
        assertEquals(403, pendingLogin.code())

        val logoutRes = patientApi.revokeSession()
        assertTrue(logoutRes.isSuccessful)
        val afterRevoke = patientApi.getMyProfile()
        assertEquals(401, afterRevoke.code())
        Log.i("NUTRICARE_MOBILE_E2E", "Complete Physical Mobile Backend E2E PASSED cleanly!")
    }

    @Test
    fun livePhysicalMobileScreenNavigationNegativeUiAndPortalFlow() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val suffix = UUID.randomUUID().toString().take(8)
        val syntheticEmail = "ui-nav-$suffix@nutricare.ai"

        ActivityScenario.launch(MainActivity::class.java).use {
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty() ||
                    composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()
            }
            if (composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithText("Skip").performClick()
            }
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()
            }

            // 1. Verify Doctor Portal & Admin Portal screens open and navigate back cleanly
            composeRule.onNodeWithText("Doctor Portal").performScrollTo().performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Login as Doctor").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Back").performClick()

            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Admin Portal").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Admin Portal").performScrollTo().performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithContentDescription("Back").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 2. Verify invalid Login shows error cleanly and does not crash
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Enter email address").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Enter email address").performTextInput("missing-$suffix@nutricare.ai")
            composeRule.onNodeWithText("Enter your password").performTextInput("WrongPass!123")
            composeRule.onNodeWithText("Login").performScrollTo().performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Invalid", substring = true).fetchSemanticsNodes().isNotEmpty()
            }

            // 3. Sign up -> Profile Setup -> Dashboard
            composeRule.onNodeWithText("Create Account").performScrollTo().performClick()
            composeRule.onNodeWithText("Enter your full name").performTextInput("Synthetic Nav Patient")
            composeRule.onNodeWithText("Enter email address").performTextInput(syntheticEmail)
            composeRule.onNodeWithText("Enter password").performTextInput("SyntheticPass!123")
            composeRule.onNodeWithText("Confirm your password").performTextInput("SyntheticPass!123")
            composeRule.onNodeWithText("Sign Up").performScrollTo().performClick()

            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithText("Continue to Dashboard").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Continue to Dashboard").performScrollTo().performClick()
            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithTag("chatbot_fab").fetchSemanticsNodes().isNotEmpty()
            }

            // 4. Open My Diet Plan (Food Analysis & ML Research Models) -> Back
            composeRule.onNodeWithText("My Diet Plan").performScrollTo().performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Food Analysis & Meal Plan").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("ML Models Status (Research-Only)").performScrollTo().assertIsDisplayed()
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 5. Open Daily Progress Tracking -> Save Daily Monitoring -> Back
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Daily Progress Tracking").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Daily Progress Tracking").performScrollTo().performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Daily Dietary Monitoring").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Save Daily Monitoring Log").performScrollTo().performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Daily Dietary Monitoring").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 6. Open Notifications & Reminders -> Add Water Alert -> Back
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithContentDescription("Notifications").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Notifications").performClick()
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithText("Notifications & Reminders").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithText("Add Water Alert").performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Hydration Check-In", substring = true).fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 7. Logout back to Onboarding / Login screen cleanly
            composeRule.waitUntil(5_000) {
                composeRule.onAllNodesWithContentDescription("Logout").fetchSemanticsNodes().isNotEmpty()
            }
            composeRule.onNodeWithContentDescription("Logout").performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty() ||
                    composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()
            }
            Log.i("NUTRICARE_MOBILE_E2E", "Complete Physical Screen Navigation + Negative UI Flow PASSED!")
        }
    }
}
