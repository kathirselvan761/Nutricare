package com.example.nutricare.data.remote

import com.example.nutricare.model.HealthSurveyCreateRequest
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.HealthSurveyUpdateRequest
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

interface HealthSurveyApiService {
    @POST("api/health-surveys/")
    suspend fun createHealthSurvey(
        @Body request: HealthSurveyCreateRequest
    ): Response<HealthSurveyResponse>

    @GET("api/health-surveys/{patient_id}")
    suspend fun getHealthSurvey(
        @Path("patient_id") patientId: String
    ): Response<HealthSurveyResponse>

    @PUT("api/health-surveys/{patient_id}")
    suspend fun updateHealthSurvey(
        @Path("patient_id") patientId: String,
        @Body request: HealthSurveyUpdateRequest
    ): Response<HealthSurveyResponse>
}
