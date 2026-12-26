package com.example.nutricare

import android.graphics.Bitmap
import android.os.Environment
import android.util.Log
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.test.hasProgressBarRangeInfo
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeDown
import androidx.compose.ui.test.swipeUp
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.example.nutricare.data.remote.RetrofitClient
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.FileOutputStream

@RunWith(AndroidJUnit4::class)
class DocumentationScreenshotTest {

    @get:Rule
    val composeRule = createEmptyComposeRule()

    private fun arg(key: String, default: String = ""): String =
        InstrumentationRegistry.getArguments().getString(key)?.takeIf { it.isNotBlank() } ?: default

    private fun waitIdle(ms: Long = 10_000) {
        try {
            composeRule.waitUntil(ms) {
                composeRule.onAllNodes(hasProgressBarRangeInfo(ProgressBarRangeInfo.Indeterminate))
                    .fetchSemanticsNodes().isEmpty()
            }
        } catch (_: Throwable) {}
        composeRule.waitForIdle()
        Thread.sleep(600)
    }

    private fun waitForText(text: String, substring: Boolean = true, ms: Long = 15_000): Boolean {
        return try {
            composeRule.waitUntil(ms) {
                composeRule.onAllNodesWithText(text, substring = substring).fetchSemanticsNodes().isNotEmpty()
            }
            true
        } catch (_: Throwable) {
            false
        }
    }

    private fun swipeContentUp() {
        // Explicit full-screen swipe via UIAutomation/input ensures nested LazyColumn/verticalScroll actually scrolls
        val uiAuto = InstrumentationRegistry.getInstrumentation().uiAutomation
        uiAuto.executeShellCommand("input swipe 540 1900 540 480 350")
        Thread.sleep(950)
        composeRule.waitForIdle()
    }

    private fun swipeContentDown() {
        val uiAuto = InstrumentationRegistry.getInstrumentation().uiAutomation
        uiAuto.executeShellCommand("input swipe 540 500 540 1950 350")
        Thread.sleep(850)
        composeRule.waitForIdle()
    }

    private fun scrollToTextAndClick(text: String, substring: Boolean = true, maxSwipes: Int = 8): Boolean {
        repeat(maxSwipes) {
            val nodes = composeRule.onAllNodesWithText(text, substring = substring).fetchSemanticsNodes()
            if (nodes.isNotEmpty()) {
                try {
                    composeRule.onAllNodesWithText(text, substring = substring).onFirst().performScrollTo()
                } catch (_: Throwable) {}
                composeRule.onAllNodesWithText(text, substring = substring).onFirst().performClick()
                return true
            }
            swipeContentUp()
        }
        return false
    }

    private fun capture(folder: String, filename: String) {
        waitIdle(8_000)
        // Dismiss soft keyboard if visible by pressing back only when needed (no-op otherwise)
        val uiAuto = InstrumentationRegistry.getInstrumentation().uiAutomation
        val bmp = uiAuto.takeScreenshot()
        if (bmp == null) {
            Log.w("DOC_SHOT", "NULL_BITMAP $folder/$filename")
            return
        }
        val baseDir = File(
            InstrumentationRegistry.getInstrumentation().targetContext.getExternalFilesDir(Environment.DIRECTORY_PICTURES),
            "NutriCareDocShots/$folder"
        )
        baseDir.mkdirs()
        val out = File(baseDir, filename)
        FileOutputStream(out).use { fos ->
            bmp.compress(Bitmap.CompressFormat.PNG, 100, fos)
        }
        bmp.recycle()
        Log.i("DOC_SHOT", "SAVED $folder/$filename (${out.length()} bytes)")
    }

    private fun backToPrevious() {
        val backs = composeRule.onAllNodesWithContentDescription("Back").fetchSemanticsNodes()
        if (backs.isNotEmpty()) {
            composeRule.onAllNodesWithContentDescription("Back").onFirst().performClick()
        } else {
            val txtBacks = composeRule.onAllNodesWithText("Back").fetchSemanticsNodes()
            if (txtBacks.isNotEmpty()) {
                composeRule.onAllNodesWithText("Back").onFirst().performClick()
            } else {
                InstrumentationRegistry.getInstrumentation().uiAutomation.performGlobalAction(
                    android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK
                )
            }
        }
        Thread.sleep(900)
    }

    private fun skipOnboarding(captureOnboarding: Boolean = false) {
        waitForText("Skip", substring = false, ms = 8_000)
        if (captureOnboarding && composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
            capture("01_Patient_Module", "01_Onboarding_Screen.png")
        }
        repeat(3) {
            if (composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithText("Skip").performClick()
                Thread.sleep(500)
            }
        }
        waitForText("Login", substring = false, ms = 8_000)
    }

    private fun logoutToLogin() {
        repeat(3) {
            if (composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()) return
            val logouts = composeRule.onAllNodesWithContentDescription("Logout").fetchSemanticsNodes()
            if (logouts.isNotEmpty()) {
                composeRule.onAllNodesWithContentDescription("Logout").onFirst().performClick()
                waitForText("Login", substring = false, ms = 10_000)
                return
            }
            backToPrevious()
        }
    }

    @Test
    fun captureAllDocumentationScreenshots() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val patientEmail = arg("patient_email")
        val docApprovedEmail = arg("doc_approved_email")
        val docPendingEmail = arg("doc_pending_email")
        val adminEmail = arg("admin_email")
        val demoPw = arg("demo_pw")

        ActivityScenario.launch(MainActivity::class.java).use {
            // === 01_Patient_Module ===
            skipOnboarding(captureOnboarding = true)
            capture("01_Patient_Module", "02_Patient_Login_Screen.png")

            // Signup screen
            composeRule.onNodeWithText("Create Account").performScrollTo().performClick()
            waitForText("Create your account", ms = 6_000)
            capture("01_Patient_Module", "03_Patient_Signup_Screen.png")
            composeRule.onNodeWithText("Back to Login").performScrollTo().performClick()
            waitForText("Login", substring = false, ms = 6_000)

            // Login as seeded Demo Patient (Ananya Krishnan)
            composeRule.onAllNodes(hasSetTextAction())[0].performTextReplacement(patientEmail)
            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(demoPw)
            composeRule.onNodeWithText("Login").performScrollTo().performClick()
            waitForText("PATIENT DASHBOARD", ms = 15_000)
            capture("01_Patient_Module", "04_Patient_Dashboard_Top.png")

            // Scroll dashboard bottom
            swipeContentUp()
            capture("01_Patient_Module", "05_Patient_Dashboard_Features.png")
            swipeContentDown()

            // Health Survey
            if (scrollToTextAndClick("View / Update Survey") || scrollToTextAndClick("Complete Health Survey")) {
                waitIdle(8_000)
                capture("01_Patient_Module", "06_Health_Survey_Screen.png")
                backToPrevious()
            }

            // Diet Survey
            swipeContentDown()
            if (scrollToTextAndClick("View Diet Survey") || scrollToTextAndClick("Complete Diet Survey")) {
                waitIdle(8_000)
                capture("01_Patient_Module", "07_Diet_Survey_Screen.png")
                backToPrevious()
            }

            // My Doctor
            if (scrollToTextAndClick("My Assigned Doctor") || scrollToTextAndClick("My Doctor")) {
                waitIdle(8_000)
                capture("01_Patient_Module", "08_Patient_My_Doctor_Screen.png")
                backToPrevious()
            }

            // === 02_Nutrition_Module ===
            swipeContentDown()
            if (scrollToTextAndClick("My Diet Plan")) {
                waitForText("Food Analysis & Meal Plan", ms = 10_000)
                capture("02_Nutrition_Module", "09_Food_Logs_and_Meal_Plan_Top.png")
                swipeContentUp()
                waitIdle(3_000)
                capture("02_Nutrition_Module", "10_Nutrition_Analysis_Results.png")
                swipeContentUp()
                waitIdle(3_000)
                capture("02_Nutrition_Module", "11_Educational_Meal_Plan_and_Reviews.png")
                swipeContentUp()
                waitIdle(3_000)
                capture("02_Nutrition_Module", "12_ML_Status_in_Nutrition_Screen.png")
                backToPrevious()
            }

            // Daily Progress Tracking
            swipeContentDown()
            if (scrollToTextAndClick("Daily Progress Tracking")) {
                waitForText("Daily Dietary Monitoring", ms = 8_000)
                capture("02_Nutrition_Module", "13_Daily_Progress_Tracking.png")
                backToPrevious()
            }

            // === 03_ML_Prediction_Module ===
            swipeContentDown()
            if (scrollToTextAndClick("AI Predictions")) {
                waitForText("ML Service Status", ms = 12_000)
                waitForText("Loaded Models: 3/3", ms = 12_000)
                capture("03_ML_Prediction_Module", "14_AI_Predictions_Model_Status.png")

                if (scrollToTextAndClick("Run Authorized Synthetic Diagnostic")) {
                    waitForText("Synthetic Output:", ms = 15_000)
                    capture("03_ML_Prediction_Module", "15_ML_Food_Preference_and_Compliance.png")
                    swipeContentUp()
                    waitIdle(3_000)
                    capture("03_ML_Prediction_Module", "16_ML_Health_Trend_and_Warning.png")
                }
                backToPrevious()
            }

            // === 07_Notification_Module ===
            if (composeRule.onAllNodesWithContentDescription("Notifications").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithContentDescription("Notifications").performClick()
                waitForText("Notifications & Reminders", ms = 10_000)
                capture("07_Notification_Module", "17_Patient_Notifications_Screen.png")
                swipeContentUp()
                waitIdle(3_000)
                capture("07_Notification_Module", "18_Notification_Preferences_Screen.png")
                backToPrevious()
            }

            // === 04_AI_Chatbot_Module ===
            if (composeRule.onAllNodesWithTag("chatbot_fab").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithTag("chatbot_fab").performClick()
                waitForText("NutriCare AI Assistant", ms = 10_000)
                capture("04_AI_Chatbot_Module", "19_Chatbot_Multilingual_Home.png")

                // Open History -> open seeded multilingual conversation
                composeRule.onNodeWithTag("chatbot_history").performClick()
                waitForText("Conversation History", ms = 10_000)
                capture("04_AI_Chatbot_Module", "20_Chatbot_Conversation_History.png")

                if (scrollToTextAndClick("Diabetes & South Indian Foods") || scrollToTextAndClick("Messages:")) {
                    waitIdle(6_000)
                    capture("04_AI_Chatbot_Module", "21_Chatbot_English_Conversation.png")
                    swipeContentUp()
                    waitIdle(3_000)
                    capture("04_AI_Chatbot_Module", "22_Chatbot_Tamil_and_Tanglish_Chat.png")
                }
                backToPrevious()
            }
        }
    }

    @Test
    fun captureDoctorAndAdminScreenshots() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val docApprovedEmail = arg("doc_approved_email")
        val docPendingEmail = arg("doc_pending_email")
        val adminEmail = arg("admin_email")
        val demoPw = arg("demo_pw")

        ActivityScenario.launch(MainActivity::class.java).use {
            skipOnboarding(captureOnboarding = false)

            // === 05_Doctor_Module ===
            composeRule.onNodeWithText("Register Doctor").performScrollTo().performClick()
            waitForText("Register as a Doctor", ms = 8_000)
            capture("05_Doctor_Module", "23_Doctor_Registration_Screen.png")
            backToPrevious()

            composeRule.onNodeWithText("Doctor Portal").performScrollTo().performClick()
            waitForText("Login as Doctor", ms = 8_000)
            capture("05_Doctor_Module", "24_Doctor_Login_Screen.png")

            // Pending doctor blocked
            composeRule.onAllNodes(hasSetTextAction())[0].performTextReplacement(docPendingEmail)
            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(demoPw)
            composeRule.onNodeWithText("Login as Doctor").performScrollTo().performClick()
            waitForText("Doctor Account Pending Approval", ms = 12_000)
            capture("05_Doctor_Module", "25_Doctor_Pending_Approval_Gate.png")
            composeRule.onNodeWithText("Return to Login").performClick()
            waitForText("Login as Doctor", ms = 6_000)

            // Approved doctor dashboard
            composeRule.onAllNodes(hasSetTextAction())[0].performTextReplacement(docApprovedEmail)
            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(demoPw)
            composeRule.onNodeWithText("Login as Doctor").performScrollTo().performClick()
            waitForText("DOCTOR DASHBOARD • APPROVED", ms = 15_000)
            capture("05_Doctor_Module", "26_Doctor_Dashboard_Approved.png")

            // Assigned Patients -> Ananya Krishnan
            if (scrollToTextAndClick("My Patients")) {
                waitIdle(10_000)
                capture("05_Doctor_Module", "27_Doctor_Assigned_Patients_List.png")
                if (scrollToTextAndClick("Ananya Krishnan")) {
                    waitForText("ASSIGNED PATIENT", ms = 12_000)
                    capture("05_Doctor_Module", "28_Doctor_Patient_Details.png")
                    backToPrevious()
                }
                backToPrevious()
            }

            // Review Queue & History
            if (scrollToTextAndClick("Recommendation Review Queue")) {
                waitForText("Clinician Review Queue", ms = 12_000)
                capture("05_Doctor_Module", "29_Doctor_Review_Queue_Pending.png")
                if (scrollToTextAndClick("History (")) {
                    waitIdle(8_000)
                    capture("05_Doctor_Module", "30_Doctor_Review_History.png")
                }
                backToPrevious()
            }

            logoutToLogin()

            // === 06_Admin_Module ===
            composeRule.onNodeWithText("Admin Portal").performScrollTo().performClick()
            waitForText("Login as Admin", ms = 8_000)
            capture("06_Admin_Module", "31_Admin_Login_Screen.png")

            composeRule.onAllNodes(hasSetTextAction())[0].performTextReplacement(adminEmail)
            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(demoPw)
            composeRule.onNodeWithText("Login as Admin").performScrollTo().performClick()
            waitForText("ADMIN DASHBOARD", ms = 15_000)
            capture("06_Admin_Module", "32_Admin_Dashboard_Pending_Doctors.png")

            // Open pending doctor details (Dr. Arjun Velu)
            if (composeRule.onAllNodesWithTag("admin_pending_search").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithTag("admin_pending_search").performTextReplacement("Arjun Velu")
                waitIdle(4_000)
            }
            val cardMatcher = hasText("Arjun Velu", substring = true) and !hasSetTextAction()
            if (composeRule.onAllNodes(cardMatcher).fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onAllNodes(cardMatcher).onFirst().performClick()
                waitForText("STATUS: PENDING", ms = 10_000)
                capture("06_Admin_Module", "33_Admin_Doctor_Details_Approve_Reject.png")
                backToPrevious()
            }

            // Patient Assignment screen
            if (scrollToTextAndClick("Assign Patient")) {
                waitIdle(8_000)
                capture("06_Admin_Module", "34_Admin_Assign_Patient_Screen.png")
                backToPrevious()
            }
        }
    }
}
