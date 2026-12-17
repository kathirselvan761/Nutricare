package com.example.nutricare.data.remote

import com.example.nutricare.model.AiStatusResponse
import retrofit2.Response
import retrofit2.http.GET

interface AiApiService {
    @GET("api/ai/status")
    suspend fun getAiStatus(): Response<AiStatusResponse>
}
