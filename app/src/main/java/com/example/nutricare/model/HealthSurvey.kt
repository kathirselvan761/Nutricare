package com.example.nutricare.model

data class HealthSurvey(
    val id: String = "",
    val patientId: String = "",
    val age: Int = 0,
    val gender: String = "",
    val heightCm: Double = 0.0,
    val weightKg: Double = 0.0,
    val waistCm: Double? = null,
    val diagnosedDiseases: List<String> = emptyList(),
    val diseaseDuration: String = "",
    val currentMedications: String = "",
    val familyMedicalHistory: String = "",
    val physicalActivityLevel: String = "",
    val smokingStatus: String = "",
    val submittedAt: Long = System.currentTimeMillis()
) {
    fun toMap(): Map<String, Any?> {
        return mapOf(
            "id" to id,
            "patientId" to patientId,
            "age" to age,
            "gender" to gender,
            "heightCm" to heightCm,
            "weightKg" to weightKg,
            "waistCm" to waistCm,
            "diagnosedDiseases" to diagnosedDiseases,
            "diseaseDuration" to diseaseDuration,
            "currentMedications" to currentMedications,
            "familyMedicalHistory" to familyMedicalHistory,
            "physicalActivityLevel" to physicalActivityLevel,
            "smokingStatus" to smokingStatus,
            "submittedAt" to submittedAt
        )
    }
}
