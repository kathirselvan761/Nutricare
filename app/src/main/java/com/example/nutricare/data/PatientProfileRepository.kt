package com.example.nutricare.data

import com.example.nutricare.data.remote.ChangePasswordRequest
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.PatientPhoneUpdateRequest
import com.example.nutricare.data.remote.PatientProfileResponse
import com.example.nutricare.data.remote.PatientProfileUpdateRequest
import com.example.nutricare.data.remote.PatientRecommendationResponse
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.data.remote.SessionRevokeResponse
import com.google.gson.JsonParser
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class PatientProfileRepository(
    private val apiService: PatientApiService
) {

    suspend fun getProfile(): Result<PatientProfileResponse> {
        return executeCall { apiService.getMyProfile() }
    }

    suspend fun updateProfile(
        fullName: String? = null,
        phoneNumber: String? = null
    ): Result<PatientProfileResponse> {
        return executeCall {
            apiService.updateMyProfile(
                PatientProfileUpdateRequest(
                    fullName = fullName,
                    phoneNumber = phoneNumber
                )
            )
        }
    }

    suspend fun updatePhoneNumber(phoneNumber: String): Result<PatientProfileResponse> {
        return executeCall {
            apiService.updateMyPhoneNumber(PatientPhoneUpdateRequest(phoneNumber = phoneNumber))
        }
    }

    suspend fun changePassword(
        currentPassword: String,
        newPassword: String,
        confirmNewPassword: String
    ): Result<SessionRevokeResponse> {
        return executeCall {
            apiService.changePassword(
                ChangePasswordRequest(
                    currentPassword = currentPassword,
                    newPassword = newPassword,
                    confirmNewPassword = confirmNewPassword
                )
            )
        }
    }

    suspend fun getMyRecommendations(): Result<List<PatientRecommendationResponse>> {
        return executeCall { apiService.getMyRecommendations() }
    }

    suspend fun getMyRecommendation(
        recommendationId: String
    ): Result<PatientRecommendationResponse> {
        return executeCall { apiService.getMyRecommendation(recommendationId) }
    }

    private suspend fun <T> executeCall(
        call: suspend () -> Response<T>
    ): Result<T> {
        return try {
            val response = call()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty profile response (HTTP ${response.code()})."))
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
        SafeLogger.e("PatientProfile API error | reachedServer=$reachedServer", e)
        return when (e) {
            is UnknownServiceException -> Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e)
            is ConnectException -> Exception("Could not connect to FastAPI server (${e.message}).", e)
            is SocketTimeoutException -> Exception("Connection timed out reaching FastAPI server (${e.message}).", e)
            is UnknownHostException -> Exception("Could not resolve server host (${e.message}).", e)
            is JsonParseException -> Exception("Unexpected profile JSON from server (${e.message}).", e)
            is IOException -> Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e)
            else -> e
        }
    }

    private fun mapHttpError(response: Response<*>): ApiException {
        val code = response.code()
        val url = response.raw().request.url.toString()
        SafeLogger.e("PatientProfile HTTP error | url=$url | status=$code | reachedServer=true")
        val detail = extractDetail(response.errorBody()?.string())
        val message = when (code) {
            400 -> detail ?: "Invalid request (HTTP 400)."
            401 -> detail ?: "Your session has expired or is missing (HTTP 401). Please restart the app."
            404 -> detail ?: "Patient profile not found (HTTP 404)."
            409 -> detail ?: "This value is already in use by another account (HTTP 409)."
            422 -> detail ?: "Invalid profile data (HTTP 422)."
            else -> detail ?: "Server error (HTTP $code). Please try again."
        }
        return ApiException(code, message)
    }

    private fun extractDetail(rawBody: String?): String? {
        if (rawBody.isNullOrBlank()) return null
        return try {
            val json = JsonParser.parseString(rawBody).asJsonObject
            val detailElem = json.get("detail") ?: return null
            if (detailElem.isJsonPrimitive) {
                detailElem.asString
            } else if (detailElem.isJsonArray && detailElem.asJsonArray.size() > 0) {
                detailElem.asJsonArray[0].asJsonObject.get("msg")?.asString
            } else {
                null
            }
        } catch (_: Exception) {
            null
        }
    }
}
