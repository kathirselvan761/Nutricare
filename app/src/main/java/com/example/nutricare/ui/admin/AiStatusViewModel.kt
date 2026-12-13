package com.example.nutricare.ui.admin

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AiRepository
import com.example.nutricare.model.AiStatusResponse
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class AiStatusViewModel(
    private var aiRepository: AiRepository? = null
) : ViewModel() {

    fun configureRepository(aiRepository: AiRepository) {
        if (this.aiRepository == null) {
            this.aiRepository = aiRepository
        }
    }

    var isLoading by mutableStateOf(false)
        private set
    var aiStatus by mutableStateOf<AiStatusResponse?>(null)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var lastCheckedAt by mutableStateOf<String?>(null)
        private set

    fun fetchStatus() {
        val repo = aiRepository
        if (repo == null) {
            errorMessage = "AI status client is not initialized."
            return
        }

        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = repo.fetchAiStatus()
            isLoading = false
            lastCheckedAt = formatNow()

            if (result.isSuccess) {
                val body = result.getOrThrow()
                aiStatus = body
                if (body.overallStatus.equals("unavailable", ignoreCase = true) ||
                    body.aiServer?.available == false
                ) {
                    errorMessage = body.aiServer?.error ?: "ML server is currently unavailable."
                }
            } else {
                errorMessage = result.exceptionOrNull()?.message ?: "Failed to fetch AI status."
            }
        }
    }

    fun refreshStatus() {
        fetchStatus()
    }

    private fun formatNow(): String {
        val sdf = SimpleDateFormat("MMM dd, yyyy • hh:mm:ss a", Locale.getDefault())
        return sdf.format(Date())
    }
}
