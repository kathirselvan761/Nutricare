package com.example.nutricare

import android.util.Log
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasProgressBarRangeInfo
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.ComposeTestRule
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.printToLog
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeUp
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.example.nutricare.data.ApiException
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.local.KeyValueStore
import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.local.TokenCipher
import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.RetrofitClient
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.net.HttpURLConnection
import java.net.URL

@RunWith(AndroidJUnit4::class)
class DoctorWorkflowPhysicalDeviceTest {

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

    private fun arg(key: String, default: String): String {
        val v = InstrumentationRegistry.getArguments().getString(key)
        return if (!v.isNullOrBlank()) v else default
    }

    private fun waitForText(text: String, substring: Boolean = false, timeoutMs: Long = 15_000) {
        composeRule.waitUntil(timeoutMs) {
            composeRule.onAllNodesWithText(text, substring = substring)
                .fetchSemanticsNodes().isNotEmpty()
        }
    }

    private fun skipOnboardingIfPresent() {
        composeRule.waitUntil(10_000) {
            composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty() ||
                composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty() ||
                composeRule.onAllNodesWithText("Doctor Sign In").fetchSemanticsNodes().isNotEmpty() ||
                composeRule.onAllNodesWithText("DOCTOR DASHBOARD", substring = true).fetchSemanticsNodes().isNotEmpty()
        }
        repeat(2) {
            if (composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty()) {
                composeRule.onNodeWithText("Skip").performClick()
                composeRule.waitForIdle()
            }
        }
    }

    private fun waitForLoadingFinished(timeoutMs: Long = 12_000) {
        composeRule.waitUntil(timeoutMs) {
            composeRule.onAllNodes(hasProgressBarRangeInfo(ProgressBarRangeInfo.Indeterminate))
                .fetchSemanticsNodes().isEmpty()
        }
        composeRule.waitForIdle()
    }

    private fun findInScrollableListOrScroll(text: String, substring: Boolean = true, maxSwipes: Int = 16) {
        waitForLoadingFinished()
        repeat(maxSwipes) {
            if (composeRule.onAllNodesWithText(text, substring = substring).fetchSemanticsNodes().isNotEmpty()) {
                return
            }
            composeRule.onRoot().performTouchInput { swipeUp() }
            composeRule.waitForIdle()
        }
        waitForText(text, substring = substring, timeoutMs = 8_000)
    }

    private fun findPendingDoctorAndOpen(doctorName: String) {
        waitForLoadingFinished()
        composeRule.waitUntil(8_000) {
            composeRule.onAllNodesWithTag("admin_pending_search").fetchSemanticsNodes().isNotEmpty()
        }
        composeRule.onNodeWithTag("admin_pending_search").performTextReplacement(doctorName)
        composeRule.waitForIdle()
        val cardMatcher = hasText(doctorName, substring = true) and !hasSetTextAction()
        composeRule.waitUntil(10_000) {
            composeRule.onAllNodes(cardMatcher, useUnmergedTree = false).fetchSemanticsNodes().isNotEmpty()
        }
        composeRule.onAllNodes(cardMatcher, useUnmergedTree = false).onFirst().performClick()
    }

    private fun safeScrollAndClick(node: SemanticsNodeInteraction) {
        try {
            node.performScrollTo()
        } catch (_: Throwable) {
        }
        node.performClick()
    }

    private fun safeScrollAndType(node: SemanticsNodeInteraction, value: String) {
        try {
            node.performScrollTo()
        } catch (_: Throwable) {
        }
        try {
            node.performTextInput(value)
        } catch (t: Throwable) {
            composeRule.onRoot(useUnmergedTree = true).printToLog("DOC_SEM_TREE")
            throw t
        }
    }

    private fun isLocalBackendReachable(): Boolean {
        return try {
            val conn = (URL("${BuildConfig.BASE_URL}health").openConnection() as HttpURLConnection).apply {
                connectTimeout = 1500
                readTimeout = 1500
                requestMethod = "GET"
            }
            conn.responseCode == 200
        } catch (_: Throwable) {
            false
        }
    }

    @Test
    fun test1_doctorRegister_pendingLoginBlock_andAdminApproveRejectUi() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val tag = arg("tag", "run1")
        val adminEmail = arg("admin_email", "admin-$tag@nutricare.ai")
        val adminPass = arg("admin_password", "AdminPass!123")

        val doc1Name = arg("doc1_name", "Dr. Priya Sharma $tag")
        val doc1Email = arg("doc1_email", "doc1-$tag@clinic.org")
        val doc1Pass = arg("doc1_password", "DoctorPass!123")
        val doc1License = arg("doc1_license", "MED-1-$tag")

        val doc2Name = arg("doc2_name", "Dr. Karthik Raja $tag")
        val doc2Email = arg("doc2_email", "doc2-$tag@clinic.org")
        val doc2Pass = arg("doc2_password", "DoctorPass!123")
        val doc2License = arg("doc2_license", "MED-2-$tag")

        ActivityScenario.launch(MainActivity::class.java).use {
            skipOnboardingIfPresent()
            waitForText("Register Doctor")

            // 1. Register Doctor 1 through Android UI
            composeRule.onNodeWithText("Register Doctor").performScrollTo().performClick()
            waitForText("Register as a Doctor")

            safeScrollAndType(composeRule.onNodeWithText("e.g. Dr. Asha Menon"), doc1Name)
            safeScrollAndType(composeRule.onNodeWithText("e.g. doctor@clinic.com"), doc1Email)
            safeScrollAndType(composeRule.onNodeWithText("e.g. +919876543210"), "+919800001001")
            safeScrollAndType(composeRule.onNodeWithText("e.g. MBBS, MD (Clinical Nutrition)"), "MBBS, MD (Nutrition)")
            safeScrollAndType(composeRule.onNodeWithText("e.g. Clinical Dietetics"), "Clinical Dietetics")
            safeScrollAndType(composeRule.onNodeWithText("e.g. MED-2026-001"), doc1License)
            safeScrollAndType(composeRule.onNodeWithText("Enter password"), doc1Pass)
            safeScrollAndType(composeRule.onNodeWithText("Re-enter password"), doc1Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Submit Doctor Registration"))

            waitForText("Application Submitted (PENDING)", substring = true, timeoutMs = 15_000)
            Log.i("NUTRICARE_DOC_E2E", "Doctor 1 registered via UI as PENDING: $doc1Email")
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 2. Register Doctor 2 through Android UI
            waitForText("Register Doctor")
            composeRule.onNodeWithText("Register Doctor").performScrollTo().performClick()
            waitForText("Register as a Doctor")

            safeScrollAndType(composeRule.onNodeWithText("e.g. Dr. Asha Menon"), doc2Name)
            safeScrollAndType(composeRule.onNodeWithText("e.g. doctor@clinic.com"), doc2Email)
            safeScrollAndType(composeRule.onNodeWithText("e.g. +919876543210"), "+919800001002")
            safeScrollAndType(composeRule.onNodeWithText("e.g. MBBS, MD (Clinical Nutrition)"), "MBBS, DNB")
            safeScrollAndType(composeRule.onNodeWithText("e.g. Clinical Dietetics"), "Internal Medicine")
            safeScrollAndType(composeRule.onNodeWithText("e.g. MED-2026-001"), doc2License)
            safeScrollAndType(composeRule.onNodeWithText("Enter password"), doc2Pass)
            safeScrollAndType(composeRule.onNodeWithText("Re-enter password"), doc2Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Submit Doctor Registration"))

            waitForText("Application Submitted (PENDING)", substring = true, timeoutMs = 15_000)
            Log.i("NUTRICARE_DOC_E2E", "Doctor 2 registered via UI as PENDING: $doc2Email")
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 3. Negative checks on Doctor Login: Wrong password + Pending doctor login blocked
            waitForText("Doctor Portal")
            composeRule.onNodeWithText("Doctor Portal").performScrollTo().performClick()
            waitForText("Login as Doctor")

            safeScrollAndType(composeRule.onNodeWithText("Enter doctor email"), doc1Email)
            safeScrollAndType(composeRule.onNodeWithText("Enter password"), "WrongPass!999")
            safeScrollAndClick(composeRule.onNodeWithText("Login as Doctor"))
            waitForText("Invalid", substring = true, timeoutMs = 15_000)

            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(doc1Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Doctor"))

            waitForText("Doctor Account Pending Approval", timeoutMs = 15_000)
            assertTrue(composeRule.onAllNodesWithText("DOCTOR DASHBOARD", substring = true).fetchSemanticsNodes().isEmpty())
            assertFalse(RetrofitClient.getSessionManager(ctx).hasValidSession())
            Log.i("NUTRICARE_DOC_E2E", "Pending Doctor 1 blocked from dashboard; Pending screen displayed")

            composeRule.onNodeWithText("Return to Login").performClick()
            waitForText("Doctor Sign In", timeoutMs = 5_000)
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 4. Negative check + Valid Admin Login -> Pending List -> Reject Doc 2 -> Approve Doc 1
            waitForText("Admin Portal")
            composeRule.onNodeWithText("Admin Portal").performScrollTo().performClick()
            waitForText("Login as Admin")

            safeScrollAndType(composeRule.onNodeWithText("Enter admin email"), adminEmail)
            safeScrollAndType(composeRule.onNodeWithText("Enter admin password"), "WrongAdminPass!")
            safeScrollAndClick(composeRule.onNodeWithText("Login as Admin"))
            waitForText("Invalid", substring = true, timeoutMs = 15_000)

            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(adminPass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Admin"))
            waitForText("ADMIN DASHBOARD", substring = true, timeoutMs = 15_000)
            waitForLoadingFinished()

            // Reject Doctor 2 via Android UI
            findPendingDoctorAndOpen(doc2Name)
            waitForText("STATUS: PENDING", timeoutMs = 10_000)
            composeRule.onNodeWithText("Reject Doctor").performScrollTo().performClick()
            waitForText("Confirm Doctor Rejection")
            composeRule.onNodeWithText("Confirm Rejection").performClick()
            waitForText("STATUS: REJECTED", timeoutMs = 15_000)
            waitForText("rejected and cannot access", substring = true)
            Log.i("NUTRICARE_DOC_E2E", "Admin rejected Doctor 2 via UI cleanly: $doc2Email")
            composeRule.onNodeWithContentDescription("Back").performClick()

            // Approve Doctor 1 via Android UI
            waitForText("ADMIN DASHBOARD", substring = true)
            findPendingDoctorAndOpen(doc1Name)
            waitForText("STATUS: PENDING", timeoutMs = 10_000)
            composeRule.onNodeWithText("Approve Doctor").performScrollTo().performClick()
            waitForText("Confirm Doctor Approval")
            composeRule.onNodeWithText("Confirm Approval").performClick()
            waitForText("STATUS: APPROVED", timeoutMs = 15_000)
            waitForText("This doctor is approved", substring = true)
            Log.i("NUTRICARE_DOC_E2E", "Admin approved Doctor 1 via UI cleanly: $doc1Email")
            composeRule.onNodeWithContentDescription("Back").performClick()

            // Verify Approved Doctors list shows Doctor 1 and NOT Doctor 2
            waitForText("View Approved Doctors List")
            safeScrollAndClick(composeRule.onNodeWithText("View Approved Doctors List"))
            waitForText("Approved Doctors")
            findInScrollableListOrScroll(doc1Name, substring = true)
            assertTrue(composeRule.onAllNodesWithText(doc2Name, substring = true).fetchSemanticsNodes().isEmpty())
            composeRule.onNodeWithContentDescription("Back").performClick()

            waitForText("ADMIN DASHBOARD", substring = true)
            composeRule.onNodeWithContentDescription("Logout").performClick()
            waitForText("Login", timeoutMs = 10_000)
            assertFalse(RetrofitClient.getSessionManager(ctx).hasValidSession())
        }
    }

    @Test
    fun test2_rejectedAndApprovedDoctorLogin_restart_patientDetails_andReviewDecisionsUi() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val tag = arg("tag", "run1")
        val doc1Name = arg("doc1_name", "Dr. Priya Sharma $tag")
        val doc1Email = arg("doc1_email", "doc1-$tag@clinic.org")
        val doc1Pass = arg("doc1_password", "DoctorPass!123")
        val doc2Email = arg("doc2_email", "doc2-$tag@clinic.org")
        val doc2Pass = arg("doc2_password", "DoctorPass!123")

        val patientName = arg("patient_name", "Assigned Patient $tag")
        val patientEmail = arg("patient_email", "pat-a-$tag@nutricare.ai")
        val patientPass = arg("patient_password", "PatientPass!123")
        val unassignedPatientId = arg("unassigned_patient_id", "99999999-9999-9999-9999-999999999999")

        ActivityScenario.launch(MainActivity::class.java).use {
            skipOnboardingIfPresent()
            waitForText("Doctor Portal")
            composeRule.onNodeWithText("Doctor Portal").performScrollTo().performClick()
            waitForText("Login as Doctor")

            // 1. Negative check: Rejected Doctor 2 must see distinct rejected error (not Pending screen)
            safeScrollAndType(composeRule.onNodeWithText("Enter doctor email"), doc2Email)
            safeScrollAndType(composeRule.onNodeWithText("Enter password"), doc2Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Doctor"))
            waitForText("rejected", substring = true, timeoutMs = 15_000)
            assertTrue(composeRule.onAllNodesWithText("Doctor Account Pending Approval").fetchSemanticsNodes().isEmpty())
            assertTrue(composeRule.onAllNodesWithText("DOCTOR DASHBOARD", substring = true).fetchSemanticsNodes().isEmpty())
            Log.i("NUTRICARE_DOC_E2E", "Rejected Doctor 2 blocked on login with rejected message")

            // 2. Approved Doctor 1 logs in -> navigates to Doctor Dashboard
            composeRule.onAllNodes(hasSetTextAction())[0].performTextReplacement(doc1Email)
            composeRule.onAllNodes(hasSetTextAction())[1].performTextReplacement(doc1Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Doctor"))

            waitForText("DOCTOR DASHBOARD • APPROVED", timeoutMs = 15_000)
            assertEquals("doctor", RetrofitClient.getSessionManager(ctx).getRole())
            composeRule.onNodeWithText("Doctor Profile").performScrollTo().performClick()
            waitForText("Verification: approved")
            composeRule.onNodeWithContentDescription("Back").performClick()
            waitForText("DOCTOR DASHBOARD • APPROVED")
        }

        // 3. App Restart Persistence Check: launch MainActivity again without clearing SessionManager
        ActivityScenario.launch(MainActivity::class.java).use {
            waitForText("DOCTOR DASHBOARD • APPROVED", timeoutMs = 15_000)
            Log.i("NUTRICARE_DOC_E2E", "App restart restored APPROVED Doctor Dashboard & refreshed /me")

            // Negative check: verify unassigned patient access returns 403
            runBlocking {
                val repo = DoctorRepository(
                    RetrofitClient.getSessionManager(ctx),
                    RetrofitClient.createRetrofit(RetrofitClient.getSessionManager(ctx)).create(DoctorApiService::class.java)
                )
                val deniedRes = repo.getPatientDetails(unassignedPatientId)
                assertTrue(deniedRes.isFailure)
                assertEquals(403, (deniedRes.exceptionOrNull() as? ApiException)?.statusCode)
                Log.i("NUTRICARE_DOC_E2E", "Unassigned patient 403 verified cleanly: $unassignedPatientId")
            }

            // 4. Assigned Patient Profile, Health/Disease Survey, Diet Survey & Food Analysis
            composeRule.onNodeWithText("My Patients").performScrollTo().performClick()
            waitForText("My Patients")
            findInScrollableListOrScroll(patientName, substring = true)
            composeRule.onAllNodesWithText(patientName, substring = true).onFirst().performClick()

            waitForText("ASSIGNED PATIENT", substring = true, timeoutMs = 15_000)
            composeRule.onNodeWithText("View Health Survey").performScrollTo().performClick()
            waitForText("type2_diabetes", substring = true, timeoutMs = 15_000)
            composeRule.onNodeWithContentDescription("Back").performClick()

            waitForText("View Dietary Survey")
            composeRule.onNodeWithText("View Dietary Survey").performScrollTo().performClick()
            waitForText("Vegetarian", substring = true, timeoutMs = 15_000)
            composeRule.onNodeWithContentDescription("Back").performClick()

            waitForText("View Food Analysis History")
            composeRule.onNodeWithText("View Food Analysis History").performScrollTo().performClick()
            waitForText("Analyses (", substring = true, timeoutMs = 15_000)
            composeRule.onNodeWithContentDescription("Back").performClick()

            waitForText("ASSIGNED PATIENT", substring = true)
            composeRule.onNodeWithContentDescription("Back").performClick()
            waitForText("My Patients")
            composeRule.onNodeWithContentDescription("Back").performClick()

            // 5. Clinician Recommendation Review Queue -> Approve, Modify, Reject on 3 tickets
            waitForText("Recommendation Review Queue", substring = true)
            composeRule.onNodeWithText("Recommendation Review Queue", substring = true).performScrollTo().performClick()
            waitForText("Clinician Review Queue", timeoutMs = 15_000)
            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithText("Review & Decide").fetchSemanticsNodes().size >= 3
            }

            val decisions = listOf(
                Triple("Approve", "Approve educational nutrition summary; clinical_use_allowed stays false.", "Recorded Decision (approve)"),
                Triple("Modify", "Modify dinner white rice quantity for glycemic control.", "Recorded Decision (request_modification)"),
                Triple("Reject", "Reject combination pending missing clinical laboratory results.", "Recorded Decision (reject)")
            )
            decisions.forEach { (btnLabel, notes, expectedBadge) ->
                findInScrollableListOrScroll("Review & Decide", substring = false)
                composeRule.onAllNodesWithText("Review & Decide").onFirst().let { safeScrollAndClick(it) }
                waitForText("Clinical Review Notes")
                composeRule.onAllNodes(hasSetTextAction()).onFirst().performTextReplacement(notes)
                safeScrollAndClick(composeRule.onNodeWithText(btnLabel))
                waitForText(expectedBadge, substring = true, timeoutMs = 15_000)
                Log.i("NUTRICARE_DOC_E2E", "Doctor recorded review decision '$btnLabel' -> $expectedBadge")
            }

            // Switch to History tab & verify all 3 review states preserve clinical_use_allowed=false
            safeScrollAndClick(composeRule.onNodeWithText("History (", substring = true))
            waitForText("APPROVED_FOR_EDUCATIONAL_REVIEW", substring = true)
            findInScrollableListOrScroll("MODIFICATION_REQUESTED", substring = true)
            findInScrollableListOrScroll("REJECTED_BY_DOCTOR", substring = true)

            composeRule.onNodeWithContentDescription("Back").performClick()
            waitForText("DOCTOR DASHBOARD • APPROVED")
            composeRule.onNodeWithContentDescription("Logout").performClick()
            waitForText("Login", timeoutMs = 10_000)

            // 6. Patient logs in via Mobile UI -> verifies notifications & review status on screen
            safeScrollAndType(composeRule.onNodeWithText("Enter email address"), patientEmail)
            safeScrollAndType(composeRule.onNodeWithText("Enter your password"), patientPass)
            safeScrollAndClick(composeRule.onNodeWithText("Login"))
            waitForText("My Diet Plan", timeoutMs = 15_000)

            composeRule.onNodeWithContentDescription("Notifications").performClick()
            waitForText("Notifications & Reminders", timeoutMs = 15_000)
            waitForText("Clinician Review Update", substring = true, timeoutMs = 15_000)
            composeRule.onNodeWithContentDescription("Back").performClick()

            waitForText("My Diet Plan")
            composeRule.onNodeWithText("My Diet Plan").performScrollTo().performClick()
            waitForText("Food Analysis & Meal Plan", timeoutMs = 15_000)
            findInScrollableListOrScroll("Doctor Review Status", substring = true)
            findInScrollableListOrScroll("APPROVED_FOR_EDUCATIONAL_REVIEW", substring = true)
            findInScrollableListOrScroll("Requested Modifications:", substring = true)
            findInScrollableListOrScroll("REJECTED_BY_DOCTOR", substring = true)
            findInScrollableListOrScroll("Clinical Use Allowed: false", substring = true)
            Log.i("NUTRICARE_DOC_E2E", "Patient UI confirmed notifications & all 3 doctor review states + clinical_use_allowed=false")

            composeRule.onNodeWithContentDescription("Back").performClick()
            waitForText("My Diet Plan")
            composeRule.onNodeWithContentDescription("Logout").performClick()
            composeRule.waitUntil(10_000) {
                composeRule.onAllNodesWithText("Skip").fetchSemanticsNodes().isNotEmpty() ||
                    composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()
            }
        }
    }

    @Test
    fun test3_adminNetworkFailureDuringApproval_showsErrorAndRetryRecovery() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val tag = arg("tag", "run1")
        val adminEmail = arg("admin_email", "admin-$tag@nutricare.ai")
        val adminPass = arg("admin_password", "AdminPass!123")
        val doc3Name = arg("doc3_name", "Dr. Network Test $tag")

        ActivityScenario.launch(MainActivity::class.java).use {
            skipOnboardingIfPresent()
            waitForText("Admin Portal")
            composeRule.onNodeWithText("Admin Portal").performScrollTo().performClick()
            waitForText("Login as Admin")

            safeScrollAndType(composeRule.onNodeWithText("Enter admin email"), adminEmail)
            safeScrollAndType(composeRule.onNodeWithText("Enter admin password"), adminPass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Admin"))
            waitForText("ADMIN DASHBOARD", substring = true, timeoutMs = 15_000)
            waitForLoadingFinished()

            findPendingDoctorAndOpen(doc3Name)
            waitForText("STATUS: PENDING", timeoutMs = 10_000)

            // Signal host orchestrator to drop ADB reverse tcp:8011 to induce real network outage
            Log.i("NUTRICARE_SYNC", "OPENED_DOCTOR_DETAILS_READY_TO_CUT_NETWORK")
            val cutDeadline = System.currentTimeMillis() + 12_000L
            while (System.currentTimeMillis() < cutDeadline && isLocalBackendReachable()) {
                Thread.sleep(250)
            }
            assertFalse("Host did not disable adb reverse in time", isLocalBackendReachable())
            // Allow uvicorn's 5s HTTP keep-alive idle pool socket to expire cleanly
            Thread.sleep(6_000)

            // Attempt approval while offline -> UI must catch failure cleanly and offer Retry
            composeRule.onNodeWithText("Approve Doctor").performScrollTo().performClick()
            waitForText("Confirm Doctor Approval")
            composeRule.onNodeWithText("Confirm Approval").performClick()

            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithText("Retry").fetchSemanticsNodes().isNotEmpty()
            }
            Log.i("NUTRICARE_SYNC", "NETWORK_ERROR_VERIFIED_RESTORE_NOW")

            // Wait for host to re-enable adb reverse tcp:8011 -> re-attempt Approve Doctor -> succeeds
            val restoreDeadline = System.currentTimeMillis() + 12_000L
            while (System.currentTimeMillis() < restoreDeadline && !isLocalBackendReachable()) {
                Thread.sleep(250)
            }
            assertTrue("Host did not restore adb reverse in time", isLocalBackendReachable())

            // Click Retry button after reconnect -> error clears & details reload -> then Approve
            composeRule.onNodeWithText("Retry").performClick()
            waitForLoadingFinished()
            waitForText("STATUS: PENDING", timeoutMs = 10_000)

            composeRule.onNodeWithText("Approve Doctor").performScrollTo().performClick()
            waitForText("Confirm Doctor Approval")
            composeRule.onNodeWithText("Confirm Approval").performClick()
            waitForText("STATUS: APPROVED", timeoutMs = 15_000)
            Log.i("NUTRICARE_DOC_E2E", "Network failure during approval recovered cleanly on Retry/Approve!")
        }
    }

    @Test
    fun test4_revokedOrRejectedDoctorSessionOnRestart_redirectsOutOfDashboard() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        RetrofitClient.getSessionManager(ctx).clearSession()

        val tag = arg("tag", "run1")
        val doc4Email = arg("doc4_email", "doc4-$tag@clinic.org")
        val doc4Pass = arg("doc4_password", "DoctorPass!123")

        ActivityScenario.launch(MainActivity::class.java).use {
            skipOnboardingIfPresent()
            waitForText("Doctor Portal")
            composeRule.onNodeWithText("Doctor Portal").performScrollTo().performClick()
            waitForText("Login as Doctor")

            safeScrollAndType(composeRule.onNodeWithText("Enter doctor email"), doc4Email)
            safeScrollAndType(composeRule.onNodeWithText("Enter password"), doc4Pass)
            safeScrollAndClick(composeRule.onNodeWithText("Login as Doctor"))
            waitForText("DOCTOR DASHBOARD • APPROVED", timeoutMs = 15_000)
        }

        // Ask host to revoke Doctor 4 in DB while session exists locally, then restart app
        Log.i("NUTRICARE_SYNC", "DOCTOR4_LOGGED_IN_READY_TO_REVOKE")
        val revokeDeadline = System.currentTimeMillis() + 12_000L
        val repo = DoctorRepository(
            RetrofitClient.getSessionManager(ctx),
            RetrofitClient.createRetrofit(RetrofitClient.getSessionManager(ctx)).create(DoctorApiService::class.java)
        )
        runBlocking {
            while (System.currentTimeMillis() < revokeDeadline) {
                val res = repo.getMyProfile()
                if (res.isFailure) break
                Thread.sleep(250)
            }
        }

        ActivityScenario.launch(MainActivity::class.java).use {
            composeRule.waitUntil(15_000) {
                composeRule.onAllNodesWithText("Login").fetchSemanticsNodes().isNotEmpty()
            }
            assertFalse(RetrofitClient.getSessionManager(ctx).hasValidSession())
            Log.i("NUTRICARE_DOC_E2E", "Revoked doctor redirected out of Dashboard cleanly on restart!")
        }
    }
}
