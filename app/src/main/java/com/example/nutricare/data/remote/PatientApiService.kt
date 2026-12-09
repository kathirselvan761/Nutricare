package com.example.nutricare.data.remote

import com.google.gson.annotations.SerializedName
import retrofit2.Response
import retrofit2.http.POST

data class AnonymousPatientResponse(
    @SerializedName("patient_id") val patientId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String
)

interface PatientApiService {
    @POST("api/patients/anonymous")
    suspend fun createAnonymousPatient(): Response<AnonymousPatientResponse>
}
