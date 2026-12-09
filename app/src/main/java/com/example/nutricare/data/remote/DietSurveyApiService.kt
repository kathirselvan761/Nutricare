package com.example.nutricare.data.remote

import com.example.nutricare.model.DietSurveyCreateRequest
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.DietSurveyUpdateRequest
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

interface DietSurveyApiService {
    @POST("api/diet-surveys/")
    suspend fun createDietSurvey(
        @Body request: DietSurveyCreateRequest
    ): Response<DietSurveyResponse>

    @GET("api/diet-surveys/{patient_id}")
    suspend fun getDietSurvey(
        @Path("patient_id") patientId: String
    ): Response<DietSurveyResponse>

    @PUT("api/diet-surveys/{patient_id}")
    suspend fun updateDietSurvey(
        @Path("patient_id") patientId: String,
        @Body request: DietSurveyUpdateRequest
    ): Response<DietSurveyResponse>
}
