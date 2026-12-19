package com.example.nutricare.chatbot.ui

import com.example.nutricare.chatbot.model.ChatMessageRecordDto
import com.example.nutricare.chatbot.model.ChatSessionInfoDto

data class ChatbotUiState(
    val isLoading: Boolean = false,
    val sessions: List<ChatSessionInfoDto> = emptyList(),
    val activeSessionId: String? = null,
    val messages: List<ChatMessageRecordDto> = emptyList(),
    val selectedLanguage: String = "auto",
    val isEmergencyBannerVisible: Boolean = false,
    val disclaimer: String = "Educational prototype only (clinical_use_allowed=false). Consult your physician for medical care.",
    val errorMessage: String? = null,
    val lastFailedMessage: String? = null,
    val feedbackSubmittedMessageId: String? = null
)
