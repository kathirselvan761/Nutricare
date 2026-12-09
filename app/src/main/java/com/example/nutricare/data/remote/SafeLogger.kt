package com.example.nutricare.data.remote

import android.util.Log

internal object SafeLogger {
    private const val TAG = "NutriCareNet"

    fun d(message: String) {
        try {
            Log.d(TAG, message)
        } catch (_: RuntimeException) {
            // Fallback for pure JVM unit tests where android.util.Log is not mocked
            println("[$TAG] $message")
        }
    }

    fun e(message: String, throwable: Throwable? = null) {
        try {
            if (throwable != null) {
                Log.e(TAG, "$message | ${throwable::class.java.simpleName}: ${throwable.message}")
            } else {
                Log.e(TAG, message)
            }
        } catch (_: RuntimeException) {
            println("[$TAG] ERROR: $message | ${throwable?.let { "${it::class.java.simpleName}: ${it.message}" } ?: ""}")
        }
    }
}
