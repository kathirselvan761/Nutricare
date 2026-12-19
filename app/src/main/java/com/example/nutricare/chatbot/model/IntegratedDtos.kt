package com.example.nutricare.chatbot.model

import com.google.gson.annotations.SerializedName

data class IntegratedFoodLogDto(
    @SerializedName("meal_date") val mealDate: String,
    @SerializedName("meal_type") val mealType: String,
    @SerializedName("food_name") val foodName: String,
    @SerializedName("quantity") val quantity: Double,
    @SerializedName("quantity_unit") val quantityUnit: String = "g",
    @SerializedName("preparation_method") val preparationMethod: String? = null
)

data class IntegratedPatientProfileDto(
    @SerializedName("patient_identifier") val patientIdentifier: String,
    @SerializedName("age") val age: Double,
    @SerializedName("gender_or_sex") val genderOrSex: String? = null,
    @SerializedName("height_cm") val heightCm: Double,
    @SerializedName("weight_kg") val weightKg: Double,
    @SerializedName("diagnosed_conditions") val diagnosedConditions: List<String>,
    @SerializedName("disease_severity_or_stage") val diseaseSeverityOrStage: String? = null,
    @SerializedName("allergies") val allergies: List<String> = emptyList(),
    @SerializedName("food_intolerances") val foodIntolerances: List<String> = emptyList(),
    @SerializedName("dietary_preferences") val dietaryPreferences: List<String> = emptyList(),
    @SerializedName("season") val season: String = "summer",
    @SerializedName("language") val language: String = "auto"
)

data class IntegratedCompleteRequestDto(
    @SerializedName("profile") val profile: IntegratedPatientProfileDto,
    @SerializedName("food_logs") val foodLogs: List<IntegratedFoodLogDto>,
    @SerializedName("query") val query: String
)

data class DoctorReviewContractDto(
    @SerializedName("review_ticket_id") val reviewTicketId: String,
    @SerializedName("approval_state") val approvalState: String,
    @SerializedName("patient_release_allowed") val patientReleaseAllowed: Boolean,
    @SerializedName("pending_action_count") val pendingActionCount: Int,
    @SerializedName("blocked_food_count") val blockedFoodCount: Int
)

data class MonitoringNotificationContractDto(
    @SerializedName("notification_id") val notificationId: String,
    @SerializedName("notification_type") val notificationType: String,
    @SerializedName("title") val title: String,
    @SerializedName("message") val message: String,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean,
    @SerializedName("timestamp_utc") val timestampUtc: String
)

data class IntegratedCompleteResponseDto(
    @SerializedName("success") val success: Boolean,
    @SerializedName("emergency") val emergency: Boolean,
    @SerializedName("response_language") val responseLanguage: String,
    @SerializedName("intent") val intent: String,
    @SerializedName("unified_database_record_count") val unifiedDatabaseRecordCount: Int,
    @SerializedName("chatbot_response") val chatbotResponse: String,
    @SerializedName("doctor_review_contract") val doctorReviewContract: DoctorReviewContractDto,
    @SerializedName("monitoring_notification_contract") val monitoringNotificationContract: MonitoringNotificationContractDto,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean,
    @SerializedName("disclaimer") val disclaimer: String
)
