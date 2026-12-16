package com.example.nutricare.data.remote

import com.example.nutricare.model.FoodPredictionHistoryResponse
import com.example.nutricare.model.ResearchPredictionRequest
import com.example.nutricare.model.ResearchPredictionResponse
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

/**
 * Prepared Retrofit interface for FastAPI research prediction endpoints.
 * Note: These endpoints are gated by backend ML_RESEARCH_INFERENCE_ENABLED=false
 * and ML server /safety flags, and must NOT be executed until authorized.
 * Inner `prediction_result` keys remain pending ML team response contract verification.
 */
interface AiPredictionApiService {

    @GET("api/ai/research/predictions")
    suspend fun getFoodPredictionHistory(
        @Query("limit") limit: Int = 20,
        @Query("offset") offset: Int = 0
    ): Response<FoodPredictionHistoryResponse>

    @POST("api/ai/research/predict/food")
    suspend fun predictFoodResearch(
        @Body request: ResearchPredictionRequest
    ): Response<ResearchPredictionResponse>

    @POST("api/ai/research/predict/compliance")
    suspend fun predictComplianceResearch(
        @Body request: ResearchPredictionRequest
    ): Response<ResearchPredictionResponse>

    @POST("api/ai/research/predict/health")
    suspend fun predictHealthResearch(
        @Body request: ResearchPredictionRequest
    ): Response<ResearchPredictionResponse>

    @POST("api/ai/research/predict/all")
    suspend fun predictAllResearch(
        @Body request: ResearchPredictionRequest
    ): Response<ResearchPredictionResponse>
}
