package com.example.nutricare.data

import com.example.nutricare.data.remote.DoctorApiService
import com.example.nutricare.data.remote.DoctorRegisterRequest
import com.example.nutricare.data.remote.DoctorRegisterResponse
import com.example.nutricare.data.remote.SafeLogger
import com.google.gson.JsonParseException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException

class DoctorRepository(
    private val apiService: DoctorApiService
) {

    suspend fun registerDoctor(request: DoctorRegisterRequest): Result<DoctorRegisterResponse> {
        return try {
            val response = apiService.registerDoctor(request)
            val url = response.raw().request.url.toString()
            if (response.isSuccessful) {
                val body = response.body()
                if (body != null) {
                    SafeLogger.d("Doctor registration success | url=$url | status=${response.code()} | reachedServer=true")
                    Result.success(body)
                } else {
                    Result.failure(Exception("Server returned an empty doctor registration response."))
                }
            } else {
                val code = response.code()
                SafeLogger.e("Doctor registration HTTP error | url=$url | status=$code | reachedServer=true")
                val msg = when (code) {
                    409 -> "Email or medical license number is already registered."
                    422 -> "Please check your registration details (password min 8 chars)."
                    else -> "Doctor registration failed (HTTP $code)."
                }
                Result.failure(ApiException(code, msg))
            }
        } catch (e: UnknownServiceException) {
            SafeLogger.e("Doctor API cleartext blocked | reachedServer=false", e)
            Result.failure(Exception("Cleartext HTTP blocked by network security policy: ${e.message}", e))
        } catch (e: ConnectException) {
            SafeLogger.e("Doctor API connection refused | reachedServer=false", e)
            Result.failure(Exception("Could not connect to FastAPI server (${e.message}).", e))
        } catch (e: SocketTimeoutException) {
            SafeLogger.e("Doctor API timeout | reachedServer=false", e)
            Result.failure(Exception("Connection timed out reaching FastAPI server (${e.message}).", e))
        } catch (e: UnknownHostException) {
            SafeLogger.e("Doctor API unknown host | reachedServer=false", e)
            Result.failure(Exception("Could not resolve server host (${e.message}).", e))
        } catch (e: JsonParseException) {
            SafeLogger.e("Doctor API JSON parse error | reachedServer=true", e)
            Result.failure(Exception("Unexpected response format (${e.message}).", e))
        } catch (e: IOException) {
            SafeLogger.e("Doctor API I/O error | reachedServer=false", e)
            Result.failure(Exception("I/O error (${e::class.java.simpleName}): ${e.message}", e))
        } catch (e: Exception) {
            SafeLogger.e("Doctor API unexpected error", e)
            Result.failure(e)
        }
    }
}
