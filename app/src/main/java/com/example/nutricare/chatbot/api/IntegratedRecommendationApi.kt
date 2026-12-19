package com.example.nutricare.chatbot.api

import com.example.nutricare.chatbot.model.IntegratedCompleteRequestDto
import com.example.nutricare.chatbot.model.IntegratedCompleteResponseDto
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST

interface IntegratedRecommendationApi {

    @GET("api/v1/chatbot/integrated/contracts")
    suspend fun getIntegrationContracts(): Map<String, Any>

    @POST("api/v1/chatbot/integrated/complete-analysis")
    suspend fun runCompleteAnalysis(
        @Header("Authorization") bearerToken: String,
        @Body request: IntegratedCompleteRequestDto
    ): IntegratedCompleteResponseDto
}
