package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.SafeLogger
import com.google.gson.JsonParseException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class SessionRepository(
    private val sessionManager: SessionManager,
    private val patientApiService: PatientApiService
) {
    private val initMutex = Mutex()

    /**
     * Ensures an anonymous patient UUID and Bearer token are available locally.
     * Reuses an existing valid session across restarts and prevents concurrent creation calls.
     */
    suspend fun ensureSessionInitialized(): Result<String> = initMutex.withLock {
        val existingPatientId = sessionManager.getPatientId()
        val existingToken = sessionManager.getAccessToken()
        if (!existingPatientId.isNullOrBlank() && !existingToken.isNullOrBlank()) {
            return Result.success(existingPatientId)
        }

        return try {
            val response = patientApiService.createAnonymousPatient()
            val requestUrl = response.raw().request.url.toString()

            if (response.isSuccessful) {
                val body = response.body()
                if (body != null && body.patientId.isNotBlank() && body.accessToken.isNotBlank()) {
                    sessionManager.saveSession(body.patientId, body.accessToken)
                    SafeLogger.d("Session initialized | url=$requestUrl | status=${response.code()} | reachedServer=true")
                    Result.success(body.patientId)
                } else {
                    SafeLogger.e("Invalid anonymous session response | url=$requestUrl | status=${response.code()} | reachedServer=true")
                    Result.failure(Exception("Server returned an incomplete anonymous session response (HTTP ${response.code()})."))
                }
            } else {
                SafeLogger.e("Session initialization failed | url=$requestUrl | status=${response.code()} | reachedServer=true")
                Result.failure(
                    ApiException(
                        response.code(),
                        "Failed to initialize patient session (HTTP ${response.code()})."
                    )
                )
            }
        } catch (e: UnknownServiceException) {
            SafeLogger.e("Cleartext HTTP blocked | reachedServer=false", e)
            Result.failure(
                Exception("Cleartext HTTP traffic was blocked by Android network security policy: ${e.message}", e)
            )
        } catch (e: ConnectException) {
            SafeLogger.e("Connection refused/unreachable | reachedServer=false", e)
            Result.failure(
                Exception("Could not connect to FastAPI server (${e.message}). Ensure backend runs with --host 0.0.0.0 and port 8000 is open.", e)
            )
        } catch (e: SocketTimeoutException) {
            SafeLogger.e("Connection timed out | reachedServer=false", e)
            Result.failure(
                Exception("Connection timed out reaching FastAPI server (${e.message}).", e)
            )
        } catch (e: UnknownHostException) {
            SafeLogger.e("Unknown host | reachedServer=false", e)
            Result.failure(
                Exception("Could not resolve server host (${e.message}). Check BASE_URL.", e)
            )
        } catch (e: JsonParseException) {
            SafeLogger.e("DTO parsing failure | reachedServer=true", e)
            Result.failure(
                Exception("Unexpected session JSON format from server (${e.message}).", e)
            )
        } catch (e: IOException) {
            SafeLogger.e("I/O error during session initialization | reachedServer=false", e)
            Result.failure(
                Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e)
            )
        } catch (e: Exception) {
            SafeLogger.e("Unexpected error during session initialization", e)
            Result.failure(e)
        }
    }

    fun getStoredPatientId(): String? = sessionManager.getPatientId()

    fun hasValidSession(): Boolean = sessionManager.hasValidSession()

    fun clearSession() {
        sessionManager.clearSession()
    }
}
