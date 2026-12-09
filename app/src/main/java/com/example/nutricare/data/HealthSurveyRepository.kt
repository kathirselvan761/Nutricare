package com.example.nutricare.data

import com.example.nutricare.data.remote.HealthSurveyApiService
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.HealthSurveyCreateRequest
import com.example.nutricare.model.HealthSurveyResponse
import com.example.nutricare.model.HealthSurveyUpdateRequest
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class HealthSurveyRepository(
    private val apiService: HealthSurveyApiService
) {

    suspend fun createHealthSurvey(request: HealthSurveyCreateRequest): Result<HealthSurveyResponse> {
        return executeCall { apiService.createHealthSurvey(request) }
    }

    /**
     * Retrieves the latest health survey for [patientId].
     * Returns Result.success(null) if the backend responds with 404 (no survey submitted yet).
     */
    suspend fun getHealthSurvey(patientId: String): Result<HealthSurveyResponse?> {
        return try {
            val response = apiService.getHealthSurvey(patientId)
            when {
                response.isSuccessful -> Result.success(response.body())
                response.code() == 404 -> Result.success(null)
                else -> Result.failure(mapHttpError(response))
            }
        } catch (e: Exception) {
            Result.failure(mapException(e))
        }
    }

    suspend fun updateHealthSurvey(
        patientId: String,
        request: HealthSurveyUpdateRequest
    ): Result<HealthSurveyResponse> {
        return executeCall { apiService.updateHealthSurvey(patientId, request) }
    }

    private suspend fun executeCall(
        call: suspend () -> Response<HealthSurveyResponse>
    ): Result<HealthSurveyResponse> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty response (HTTP ${response.code()})."))
                }
            } else {
                Result.failure(mapHttpError(response))
            }
        } catch (e: Exception) {
            Result.failure(mapException(e))
        }
    }

    private fun mapException(e: Exception): Exception {
        val reachedServer = e is JsonParseException
        SafeLogger.e("HealthSurvey API error | reachedServer=$reachedServer", e)
        return when (e) {
            is UnknownServiceException -> Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e)
            is ConnectException -> Exception("Could not connect to FastAPI server (${e.message}).", e)
            is SocketTimeoutException -> Exception("Connection timed out reaching FastAPI server (${e.message}).", e)
            is UnknownHostException -> Exception("Could not resolve server host (${e.message}).", e)
            is JsonParseException -> Exception("Unexpected response JSON from server (${e.message}).", e)
            is IOException -> Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e)
            else -> e
        }
    }

    private fun mapHttpError(response: Response<*>): ApiException {
        val code = response.code()
        val url = response.raw().request.url.toString()
        SafeLogger.e("HealthSurvey HTTP error | url=$url | status=$code | reachedServer=true")
        val message = when (code) {
            401 -> "Your session has expired or is missing (HTTP 401). Please restart the app."
            403 -> "You are not authorized to access this health survey (HTTP 403)."
            404 -> "Health survey record not found (HTTP 404)."
            422 -> "Invalid health survey data (HTTP 422). Please check your entries."
            else -> "Server error (HTTP $code). Please try again."
        }
        return ApiException(code, message)
    }
}
