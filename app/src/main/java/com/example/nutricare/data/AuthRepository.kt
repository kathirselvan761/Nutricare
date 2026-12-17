package com.example.nutricare.data

import com.example.nutricare.data.local.SessionManager
import com.example.nutricare.data.remote.AuthLoginRequest
import com.example.nutricare.data.remote.AuthRegisterRequest
import com.example.nutricare.data.remote.AuthResponse
import com.example.nutricare.data.remote.PatientApiService
import com.example.nutricare.data.remote.SafeLogger
import com.google.gson.JsonParseException
import retrofit2.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class AuthRepository(
    private val sessionManager: SessionManager,
    private val apiService: PatientApiService
) {

    suspend fun register(
        fullName: String,
        email: String,
        password: String,
        phoneNumber: String? = null
    ): Result<AuthResponse> {
        return executeAuthCall {
            apiService.register(
                AuthRegisterRequest(
                    fullName = fullName.trim(),
                    email = email.trim(),
                    password = password,
                    phoneNumber = phoneNumber?.trim()?.takeIf { it.isNotEmpty() }
                )
            )
        }
    }

    suspend fun login(email: String, password: String): Result<AuthResponse> {
        return executeAuthCall {
            apiService.login(
                AuthLoginRequest(
                    email = email.trim(),
                    password = password
                )
            )
        }
    }

    suspend fun logout(): Result<Unit> {
        return try {
            if (sessionManager.hasValidSession()) {
                val res = apiService.revokeSession()
                SafeLogger.d("Session revoke | status=${res.code()} | reachedServer=true")
            }
            Result.success(Unit)
        } catch (e: Exception) {
            SafeLogger.e("Session revoke failed; clearing local session", e)
            Result.failure(e)
        } finally {
            sessionManager.clearSession()
        }
    }

    fun hasValidSession(): Boolean = sessionManager.hasValidSession()

    private suspend fun executeAuthCall(
        call: suspend () -> Response<AuthResponse>
    ): Result<AuthResponse> {
        return try {
            val response = call()
            val url = response.raw().request.url.toString()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null && body.patientId.isNotBlank() && body.accessToken.isNotBlank()) {
                    sessionManager.saveSession(body.patientId, body.accessToken)
                    SafeLogger.d("Auth success | url=$url | status=${response.code()} | reachedServer=true")
                    Result.success(body)
                } else {
                    SafeLogger.e("Auth empty body | url=$url | status=${response.code()} | reachedServer=true")
                    Result.failure(Exception("Server returned an incomplete authentication response."))
                }
            } else {
                val code = response.code()
                SafeLogger.e("Auth HTTP error | url=$url | status=$code | reachedServer=true")
                val message = when (code) {
                    401 -> "Invalid email or password."
                    409 -> "An account with this email already exists."
                    422 -> "Please check your name, email, and password (8-12 characters with uppercase, lowercase, number, and special character)."
                    else -> "Authentication failed (HTTP $code)."
                }
                Result.failure(ApiException(code, message))
            }
        } catch (e: UnknownServiceException) {
            SafeLogger.e("Auth cleartext blocked | reachedServer=false", e)
            Result.failure(Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e))
        } catch (e: ConnectException) {
            SafeLogger.e("Auth connection refused | reachedServer=false", e)
            Result.failure(Exception("Could not connect to FastAPI server (${e.message}).", e))
        } catch (e: SocketTimeoutException) {
            SafeLogger.e("Auth timeout | reachedServer=false", e)
            Result.failure(Exception("Connection timed out reaching FastAPI server (${e.message}).", e))
        } catch (e: UnknownHostException) {
            SafeLogger.e("Auth unknown host | reachedServer=false", e)
            Result.failure(Exception("Could not resolve server host (${e.message}).", e))
        } catch (e: JsonParseException) {
            SafeLogger.e("Auth JSON parse error | reachedServer=true", e)
            Result.failure(Exception("Unexpected authentication response format (${e.message}).", e))
        } catch (e: IOException) {
            SafeLogger.e("Auth I/O error | reachedServer=false", e)
            Result.failure(Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e))
        } catch (e: Exception) {
            SafeLogger.e("Auth unexpected error", e)
            Result.failure(e)
        }
    }
}
