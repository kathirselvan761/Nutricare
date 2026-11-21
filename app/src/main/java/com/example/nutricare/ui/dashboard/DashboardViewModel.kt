package com.example.nutricare.ui.dashboard

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.data.AuthRepository
import com.example.nutricare.data.UserRepository
import com.example.nutricare.model.User
import kotlinx.coroutines.launch

class DashboardViewModel(
    private val authRepository: AuthRepository = AuthRepository(),
    private val userRepository: UserRepository = UserRepository()
) : ViewModel() {

    var currentUserProfile by mutableStateOf<User?>(null)
        private set

    var isLoading by mutableStateOf(false)
        private set

    var errorMessage by mutableStateOf<String?>(null)
        private set

    val currentFirebaseUser = authRepository.currentUser

    init {
        loadUserProfile()
    }

    fun loadUserProfile() {
        val uid = currentFirebaseUser?.uid ?: return
        isLoading = true
        errorMessage = null

        viewModelScope.launch {
            val result = userRepository.getUser(uid)
            isLoading = false
            if (result.isSuccess) {
                currentUserProfile = result.getOrNull()
            } else {
                errorMessage = result.exceptionOrNull()?.localizedMessage ?: "Failed to load user profile"
            }
        }
    }

    fun logout(onSuccess: () -> Unit) {
        authRepository.logout()
        onSuccess()
    }
}
