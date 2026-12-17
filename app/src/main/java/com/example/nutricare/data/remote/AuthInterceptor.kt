package com.example.nutricare.data.remote

import com.example.nutricare.data.local.SessionManager
import okhttp3.Interceptor
import okhttp3.Response

class AuthInterceptor(
    private val sessionManager: SessionManager
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val originalRequest = chain.request()
        val path = originalRequest.url.encodedPath

        // Do not attach Authorization header to unauthenticated auth/bootstrap endpoints
        if (originalRequest.method.equals("POST", ignoreCase = true) && (
                path.endsWith("/api/patients/anonymous") ||
                path.endsWith("/api/auth/register") ||
                path.endsWith("/api/auth/login") ||
                path.endsWith("/api/admin/login") ||
                path.endsWith("/api/doctors/register") ||
                path.endsWith("/api/doctors/login")
            )
        ) {
            return chain.proceed(originalRequest)
        }

        val token = sessionManager.getAccessToken()
        val requestToProceed = if (!token.isNullOrBlank()) {
            originalRequest.newBuilder()
                .header("Authorization", "Bearer $token")
                .build()
        } else {
            originalRequest
        }

        return chain.proceed(requestToProceed)
    }
}
