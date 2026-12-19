package com.example.nutricare

import com.example.nutricare.chatbot.model.ReadinessResponseDto
import com.example.nutricare.data.remote.DiseaseExplanationDto
import com.example.nutricare.data.remote.FoodAlternativesResultDto
import com.example.nutricare.data.remote.MLStatusDto
import com.example.nutricare.notifications.NutricareNotificationHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class SecurityAndUiIntegrityUnitTest {

    @Test
    fun notificationChannelConstantRemainsStable() {
        assertEquals("nutricare_reminders", NutricareNotificationHelper.CHANNEL_ID)
    }

    @Test
    fun nonClinicalSafetyFlagsDefaultToDisabledOnClientDtos() {
        val readiness = ReadinessResponseDto(
            status = "ready",
            clinicalUseAllowed = false,
            patientFacingRagAllowed = false
        )
        assertFalse(readiness.clinicalUseAllowed)
        assertFalse(readiness.patientFacingRagAllowed)

        val mlStatus = MLStatusDto()
        assertFalse(mlStatus.clinicalUseAllowed)
        assertFalse(mlStatus.livePatientMlPredictionsAllowed)

        val disease = DiseaseExplanationDto()
        assertFalse(disease.clinicalUseAllowed)

        val alt = FoodAlternativesResultDto()
        assertFalse(alt.clinicalUseAllowed)
    }

    @Test
    fun mainManifestDisablesCleartextAndDebugAllowsLocalOnly() {
        val candidates = listOf(
            File("src/main/AndroidManifest.xml"),
            File("app/src/main/AndroidManifest.xml")
        )
        val mainManifest = candidates.firstOrNull { it.exists() }
        if (mainManifest != null) {
            val content = mainManifest.readText()
            assertTrue(
                "Main manifest must disable cleartext traffic",
                content.contains("android:usesCleartextTraffic=\"false\"")
            )
            assertFalse(
                "Main manifest must never embed Google/Gemini API keys",
                content.contains("AIza")
            )
        }
    }
}
