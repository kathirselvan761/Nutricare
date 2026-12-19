package com.example.nutricare.chatbot.repository

import com.example.nutricare.chatbot.api.ChatbotApi
import com.example.nutricare.chatbot.model.ChatMessageAppendRequestDto
import com.example.nutricare.chatbot.model.ChatMessageTurnResponseDto
import com.example.nutricare.chatbot.model.ChatSessionCreateRequestDto
import com.example.nutricare.chatbot.model.ChatSessionDetailDto
import com.example.nutricare.chatbot.model.ChatSessionInfoDto
import com.example.nutricare.chatbot.model.FeedbackCreateRequestDto

class ChatbotRepository(
    private val api: ChatbotApi,
    private val tokenProvider: () -> String?
) {
    private fun requireAuthHeader(): String {
        val token = tokenProvider()?.trim().orEmpty()
        require(token.isNotEmpty()) { "Missing authenticated user session token." }
        return "Bearer $token"
    }

    suspend fun createSession(title: String = "NutriCare Conversation", language: String = "auto"): Result<ChatSessionInfoDto> =
        runCatching { api.createSession(requireAuthHeader(), ChatSessionCreateRequestDto(title, language)) }

    suspend fun listSessions(): Result<List<ChatSessionInfoDto>> =
        runCatching { api.listSessions(requireAuthHeader()) }

    suspend fun getSessionDetail(sessionId: String): Result<ChatSessionDetailDto> =
        runCatching { api.getSessionDetail(requireAuthHeader(), sessionId) }

    suspend fun sendMessage(
        sessionId: String,
        message: String,
        languagePreference: String = "auto"
    ): Result<ChatMessageTurnResponseDto> =
        runCatching {
            api.sendMessage(
                requireAuthHeader(),
                sessionId,
                ChatMessageAppendRequestDto(message, languagePreference)
            )
        }

    suspend fun deleteSession(sessionId: String): Result<Unit> =
        runCatching { api.deleteSession(requireAuthHeader(), sessionId) }

    suspend fun submitFeedback(sessionId: String, messageId: String, rating: String): Result<Unit> =
        runCatching {
            api.submitFeedback(
                requireAuthHeader(),
                FeedbackCreateRequestDto(sessionId = sessionId, messageId = messageId, rating = rating)
            )
        }
}
