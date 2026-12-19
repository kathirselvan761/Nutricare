package com.example.nutricare.chatbot.api

import com.example.nutricare.chatbot.model.ChatMessageAppendRequestDto
import com.example.nutricare.chatbot.model.ChatMessageTurnResponseDto
import com.example.nutricare.chatbot.model.ChatSessionCreateRequestDto
import com.example.nutricare.chatbot.model.ChatSessionDetailDto
import com.example.nutricare.chatbot.model.ChatSessionInfoDto
import com.example.nutricare.chatbot.model.FeedbackCreateRequestDto
import com.example.nutricare.chatbot.model.ReadinessResponseDto
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path

interface ChatbotApi {

    @GET("api/v1/chatbot/ready")
    suspend fun getReadiness(): ReadinessResponseDto

    @POST("api/v1/chatbot/sessions")
    suspend fun createSession(
        @Header("Authorization") bearerToken: String,
        @Body request: ChatSessionCreateRequestDto
    ): ChatSessionInfoDto

    @GET("api/v1/chatbot/sessions")
    suspend fun listSessions(
        @Header("Authorization") bearerToken: String
    ): List<ChatSessionInfoDto>

    @GET("api/v1/chatbot/sessions/{sessionId}")
    suspend fun getSessionDetail(
        @Header("Authorization") bearerToken: String,
        @Path("sessionId") sessionId: String
    ): ChatSessionDetailDto

    @POST("api/v1/chatbot/sessions/{sessionId}/messages")
    suspend fun sendMessage(
        @Header("Authorization") bearerToken: String,
        @Path("sessionId") sessionId: String,
        @Body request: ChatMessageAppendRequestDto
    ): ChatMessageTurnResponseDto

    @DELETE("api/v1/chatbot/sessions/{sessionId}")
    suspend fun deleteSession(
        @Header("Authorization") bearerToken: String,
        @Path("sessionId") sessionId: String
    )

    @POST("api/v1/chatbot/feedback")
    suspend fun submitFeedback(
        @Header("Authorization") bearerToken: String,
        @Body request: FeedbackCreateRequestDto
    )
}
