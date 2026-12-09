package com.example.nutricare.data

import com.example.nutricare.data.remote.DietSurveyApiService
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.DietSurveyCreateRequest
import com.example.nutricare.model.DietSurveyResponse
import com.example.nutricare.model.DietSurveyUpdateRequest
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class ApiException(
    val statusCode: Int,
    override val message: String
) : Exception(message)

class DietSurveyRepository(
    private val apiService: DietSurveyApiService
) {

    suspend fun createDietSurvey(request: DietSurveyCreateRequest): Result<DietSurveyResponse> {
        return executeCall { apiService.createDietSurvey(request) }
    }

    /**
     * Retrieves the latest dietary survey for [patientId].
     * Returns Result.success(null) if the backend responds with 404 (no survey submitted yet).
     */
    suspend fun getDietSurvey(patientId: String): Result<DietSurveyResponse?> {
        return try {
            val response = apiService.getDietSurvey(patientId)
            when {
                response.isSuccessful -> Result.success(response.body())
                response.code() == 404 -> Result.success(null)
                else -> Result.failure(mapHttpError(response))
            }
        } catch (e: Exception) {
            Result.failure(mapException(e))
        }
    }

    suspend fun updateDietSurvey(
        patientId: String,
        request: DietSurveyUpdateRequest
    ): Result<DietSurveyResponse> {
        return executeCall { apiService.updateDietSurvey(patientId, request) }
    }

    private suspend fun executeCall(
        call: suspend () -> Response<DietSurveyResponse>
    ): Result<DietSurveyResponse> {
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
        SafeLogger.e("DietSurvey API error | reachedServer=$reachedServer", e)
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
        SafeLogger.e("DietSurvey HTTP error | url=$url | status=$code | reachedServer=true")
        val message = when (code) {
            401 -> "Your session has expired or is missing (HTTP 401). Please restart the app."
            403 -> "You are not authorized to access this dietary survey (HTTP 403)."
            404 -> "Dietary survey record not found (HTTP 404)."
            422 -> "Invalid dietary survey data (HTTP 422). Please check your entries."
            else -> "Server error (HTTP $code). Please try again."
        }
        return ApiException(code, message)
    }
}
