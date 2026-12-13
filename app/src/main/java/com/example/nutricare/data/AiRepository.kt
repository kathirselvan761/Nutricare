package com.example.nutricare.data

import com.example.nutricare.data.remote.AiApiService
import com.example.nutricare.data.remote.SafeLogger
import com.example.nutricare.model.AiStatusResponse
import com.google.gson.JsonParseException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class AiRepository(
    private val apiService: AiApiService
) {

    suspend fun fetchAiStatus(): Result<AiStatusResponse> {
        return try {
            val response = apiService.getAiStatus()
            val url = response.raw().request.url.toString()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    SafeLogger.d("AI status fetched | url=$url | status=${response.code()} | overall=${body.overallStatus}")
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty AI status response."))
                }
            } else {
                val code = response.code()
                SafeLogger.e("AI status HTTP error | url=$url | status=$code | reachedServer=true")
                Result.failure(ApiException(code, "Unable to fetch AI status (HTTP $code)."))
            }
        } catch (e: UnknownServiceException) {
            SafeLogger.e("AI status cleartext blocked | reachedServer=false", e)
            Result.failure(Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e))
        } catch (e: ConnectException) {
            SafeLogger.e("AI status connection refused | reachedServer=false", e)
            Result.failure(Exception("Could not connect to FastAPI server (${e.message}).", e))
        } catch (e: SocketTimeoutException) {
            SafeLogger.e("AI status timeout | reachedServer=false", e)
            Result.failure(Exception("Connection timed out reaching FastAPI server (${e.message}).", e))
        } catch (e: UnknownHostException) {
            SafeLogger.e("AI status unknown host | reachedServer=false", e)
            Result.failure(Exception("Could not resolve server host (${e.message}).", e))
        } catch (e: JsonParseException) {
            SafeLogger.e("AI status malformed JSON | reachedServer=true", e)
            Result.failure(Exception("Malformed AI status JSON from server (${e.message}).", e))
        } catch (e: IOException) {
            SafeLogger.e("AI status I/O error | reachedServer=false", e)
            Result.failure(Exception("Network error (${e::class.java.simpleName}): ${e.message}", e))
        } catch (e: Exception) {
            SafeLogger.e("AI status unexpected error", e)
            Result.failure(e)
        }
    }
}
