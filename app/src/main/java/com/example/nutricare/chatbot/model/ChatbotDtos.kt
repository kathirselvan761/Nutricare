package com.example.nutricare.chatbot.model

import com.google.gson.annotations.SerializedName

data class ChatSessionCreateRequestDto(
    @SerializedName("title") val title: String = "NutriCare Conversation",
    @SerializedName("language") val language: String = "auto"
)

data class ChatSessionInfoDto(
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("owner_user_id") val ownerUserId: String,
    @SerializedName("title") val title: String,
    @SerializedName("language") val language: String,
    @SerializedName("created_at_utc") val createdAtUtc: String,
    @SerializedName("updated_at_utc") val updatedAtUtc: String,
    @SerializedName("expires_at_utc") val expiresAtUtc: String,
    @SerializedName("message_count") val messageCount: Int
)

data class ChatMessageRecordDto(
    @SerializedName("message_id") val messageId: String,
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("role") val role: String,
    @SerializedName("content") val content: String,
    @SerializedName("detected_language") val detectedLanguage: String,
    @SerializedName("intent") val intent: String,
    @SerializedName("response_type") val responseType: String,
    @SerializedName("safety_flagged") val safetyFlagged: Boolean,
    @SerializedName("created_at_utc") val createdAtUtc: String
)

data class ChatSessionDetailDto(
    @SerializedName("session") val session: ChatSessionInfoDto,
    @SerializedName("messages") val messages: List<ChatMessageRecordDto>
)

data class ChatMessageAppendRequestDto(
    @SerializedName("message") val message: String,
    @SerializedName("language_preference") val languagePreference: String = "auto"
)

data class ChatMessageTurnResponseDto(
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("user_message") val userMessage: ChatMessageRecordDto,
    @SerializedName("assistant_message") val assistantMessage: ChatMessageRecordDto,
    @SerializedName("emergency") val emergency: Boolean,
    @SerializedName("intent") val intent: String,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean,
    @SerializedName("patient_facing_rag_allowed") val patientFacingRagAllowed: Boolean,
    @SerializedName("disclaimer") val disclaimer: String
)

data class FeedbackCreateRequestDto(
    @SerializedName("session_id") val sessionId: String?,
    @SerializedName("message_id") val messageId: String?,
    @SerializedName("rating") val rating: String,
    @SerializedName("category") val category: String = "android_ui",
    @SerializedName("comment") val comment: String = ""
)

data class ReadinessResponseDto(
    @SerializedName("status") val status: String,
    @SerializedName("clinical_use_allowed") val clinicalUseAllowed: Boolean,
    @SerializedName("patient_facing_rag_allowed") val patientFacingRagAllowed: Boolean
)
