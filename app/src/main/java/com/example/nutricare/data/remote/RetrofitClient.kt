package com.example.nutricare.data.remote

import android.content.Context
import com.example.nutricare.BuildConfig
import com.example.nutricare.chatbot.api.ChatbotApi
import com.example.nutricare.chatbot.repository.ChatbotRepository
import com.example.nutricare.data.AdminRepository
import com.example.nutricare.data.AssignmentRepository
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.DietSurveyRepository
import com.example.nutricare.data.DoctorRepository
import com.example.nutricare.data.HealthSurveyRepository
import com.example.nutricare.data.NutritionRepository
import com.example.nutricare.data.PatientProfileRepository
import com.example.nutricare.data.SessionRepository
import com.example.nutricare.data.local.SessionManager
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object RetrofitClient {

    @Volatile
    private var sessionManagerInstance: SessionManager? = null

    @Volatile
    private var retrofitInstance: Retrofit? = null

    @Volatile
    private var sessionRepositoryInstance: SessionRepository? = null

    @Volatile
    private var dietSurveyRepositoryInstance: DietSurveyRepository? = null

    @Volatile
    private var healthSurveyRepositoryInstance: HealthSurveyRepository? = null

    @Volatile
    private var patientProfileRepositoryInstance: PatientProfileRepository? = null

    @Volatile
    private var authRepositoryInstance: AuthRepository? = null

    @Volatile
    private var adminRepositoryInstance: AdminRepository? = null

    @Volatile
    private var doctorRepositoryInstance: DoctorRepository? = null

    @Volatile
    private var assignmentRepositoryInstance: AssignmentRepository? = null

    @Volatile
    private var chatbotRepositoryInstance: ChatbotRepository? = null

    @Volatile
    private var nutritionRepositoryInstance: NutritionRepository? = null

    fun createRetrofit(
        sessionManager: SessionManager,
        baseUrl: String = BuildConfig.BASE_URL
    ): Retrofit {
        val normalizedBaseUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"

        val loggingInterceptor = HttpLoggingInterceptor().apply {
            redactHeader("Authorization")
            redactHeader("Cookie")
            level = if (BuildConfig.DEBUG) {
                HttpLoggingInterceptor.Level.BASIC
            } else {
                HttpLoggingInterceptor.Level.NONE
            }
        }

        val diagnosticInterceptor = okhttp3.Interceptor { chain ->
            val request = chain.request()
            val url = request.url.toString()
            try {
                val response = chain.proceed(request)
                SafeLogger.d(
                    "HTTP ${request.method} $url | status=${response.code} | reachedServer=true"
                )
                response
            } catch (e: Exception) {
                SafeLogger.e(
                    "HTTP ${request.method} $url | reachedServer=false",
                    e
                )
                throw e
            }
        }

        val okHttpClient = OkHttpClient.Builder()
            .retryOnConnectionFailure(false)
            // Evict idle connections immediately so short-lived server keep-alive windows (e.g. uvicorn 5s / ADB reverse)
            // cannot trigger stale half-closed socket IOException ("unexpected end of stream") on subsequent taps.
            .connectionPool(okhttp3.ConnectionPool(0, 1, TimeUnit.MILLISECONDS))
            .addInterceptor(AuthInterceptor(sessionManager))
            .addInterceptor(diagnosticInterceptor)
            .addInterceptor(loggingInterceptor)
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(45, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .callTimeout(60, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(normalizedBaseUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    fun getSessionManager(context: Context): SessionManager {
        return sessionManagerInstance ?: synchronized(this) {
            sessionManagerInstance ?: SessionManager(context.applicationContext).also {
                sessionManagerInstance = it
            }
        }
    }

    private fun getRetrofit(context: Context): Retrofit {
        return retrofitInstance ?: synchronized(this) {
            retrofitInstance ?: createRetrofit(getSessionManager(context)).also {
                retrofitInstance = it
            }
        }
    }

    fun getSessionRepository(context: Context): SessionRepository {
        return sessionRepositoryInstance ?: synchronized(this) {
            sessionRepositoryInstance ?: SessionRepository(
                sessionManager = getSessionManager(context),
                patientApiService = getRetrofit(context).create(PatientApiService::class.java)
            ).also {
                sessionRepositoryInstance = it
            }
        }
    }

    fun getDietSurveyRepository(context: Context): DietSurveyRepository {
        return dietSurveyRepositoryInstance ?: synchronized(this) {
            dietSurveyRepositoryInstance ?: DietSurveyRepository(
                apiService = getRetrofit(context).create(DietSurveyApiService::class.java)
            ).also {
                dietSurveyRepositoryInstance = it
            }
        }
    }

    fun getHealthSurveyRepository(context: Context): HealthSurveyRepository {
        return healthSurveyRepositoryInstance ?: synchronized(this) {
            healthSurveyRepositoryInstance ?: HealthSurveyRepository(
                apiService = getRetrofit(context).create(HealthSurveyApiService::class.java)
            ).also {
                healthSurveyRepositoryInstance = it
            }
        }
    }

    fun getPatientProfileRepository(context: Context): PatientProfileRepository {
        return patientProfileRepositoryInstance ?: synchronized(this) {
            patientProfileRepositoryInstance ?: PatientProfileRepository(
                apiService = getRetrofit(context).create(PatientApiService::class.java)
            ).also {
                patientProfileRepositoryInstance = it
            }
        }
    }

    fun getAuthRepository(context: Context): AuthRepository {
        return authRepositoryInstance ?: synchronized(this) {
            authRepositoryInstance ?: AuthRepository(
                sessionManager = getSessionManager(context),
                apiService = getRetrofit(context).create(PatientApiService::class.java)
            ).also {
                authRepositoryInstance = it
            }
        }
    }

    fun getAdminRepository(context: Context): AdminRepository {
        return adminRepositoryInstance ?: synchronized(this) {
            adminRepositoryInstance ?: AdminRepository(
                sessionManager = getSessionManager(context),
                apiService = getRetrofit(context).create(AdminApiService::class.java)
            ).also {
                adminRepositoryInstance = it
            }
        }
    }

    fun getDoctorRepository(context: Context): DoctorRepository {
        return doctorRepositoryInstance ?: synchronized(this) {
            doctorRepositoryInstance ?: DoctorRepository(
                sessionManager = getSessionManager(context),
                apiService = getRetrofit(context).create(DoctorApiService::class.java)
            ).also {
                doctorRepositoryInstance = it
            }
        }
    }

    fun getChatbotRepository(context: Context): ChatbotRepository {
        return chatbotRepositoryInstance ?: synchronized(this) {
            chatbotRepositoryInstance ?: ChatbotRepository(
                api = getRetrofit(context).create(ChatbotApi::class.java),
                tokenProvider = { getSessionManager(context).getAccessToken() }
            ).also {
                chatbotRepositoryInstance = it
            }
        }
    }

    fun getNutritionRepository(context: Context): NutritionRepository {
        return nutritionRepositoryInstance ?: synchronized(this) {
            nutritionRepositoryInstance ?: NutritionRepository(
                apiService = getRetrofit(context).create(NutritionApiService::class.java)
            ).also {
                nutritionRepositoryInstance = it
            }
        }
    }

    fun getAssignmentRepository(context: Context): AssignmentRepository {
        return assignmentRepositoryInstance ?: synchronized(this) {
            assignmentRepositoryInstance ?: AssignmentRepository(
                adminApiService = getRetrofit(context).create(AdminApiService::class.java),
                patientApiService = getRetrofit(context).create(PatientApiService::class.java)
            ).also {
                assignmentRepositoryInstance = it
            }
        }
    }
}
