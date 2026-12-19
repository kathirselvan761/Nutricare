package com.example.nutricare.chatbot.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.nutricare.chatbot.repository.ChatbotRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class ChatbotViewModel(
    private val repository: ChatbotRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(ChatbotUiState())
    val uiState: StateFlow<ChatbotUiState> = _uiState.asStateFlow()

    fun setLanguagePreference(language: String) {
        _uiState.update { it.copy(selectedLanguage = language) }
    }

    fun loadSessions() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repository.listSessions()
                .onSuccess { list -> _uiState.update { it.copy(isLoading = false, sessions = list) } }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    fun openSession(sessionId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repository.getSessionDetail(sessionId)
                .onSuccess { detail ->
                    val anyEmergency = detail.messages.any { it.responseType == "emergency" }
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            activeSessionId = detail.session.sessionId,
                            messages = detail.messages,
                            isEmergencyBannerVisible = anyEmergency
                        )
                    }
                }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    fun startNewSession(title: String = "NutriCare Conversation") {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            repository.createSession(title = title, language = _uiState.value.selectedLanguage)
                .onSuccess { created ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            activeSessionId = created.sessionId,
                            messages = emptyList(),
                            sessions = listOf(created) + it.sessions,
                            isEmergencyBannerVisible = false
                        )
                    }
                }
                .onFailure { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
        }
    }

    private var isCreatingSession = false
    private val pendingSessionCallbacks = mutableListOf<(String) -> Unit>()

    fun ensureActiveSession(onReady: (String) -> Unit = {}) {
        val currentId = _uiState.value.activeSessionId
        if (currentId != null) {
            onReady(currentId)
            return
        }
        pendingSessionCallbacks.add(onReady)
        if (isCreatingSession) {
            return
        }
        isCreatingSession = true
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            try {
                repository.createSession(title = "NutriCare Conversation", language = _uiState.value.selectedLanguage)
                    .onSuccess { created ->
                        _uiState.update {
                            it.copy(
                                isLoading = false,
                                activeSessionId = created.sessionId,
                                messages = emptyList(),
                                sessions = listOf(created) + it.sessions,
                                isEmergencyBannerVisible = false
                            )
                        }
                        val callbacks = pendingSessionCallbacks.toList()
                        pendingSessionCallbacks.clear()
                        callbacks.forEach { it(created.sessionId) }
                    }
                    .onFailure { err ->
                        pendingSessionCallbacks.clear()
                        _uiState.update { it.copy(isLoading = false, errorMessage = err.message) }
                    }
            } finally {
                isCreatingSession = false
            }
        }
    }

    fun sendMessage(text: String) {
        val cleaned = text.trim()
        if (cleaned.isEmpty()) return
        val existingSessionId = _uiState.value.activeSessionId
        if (existingSessionId == null) {
            ensureActiveSession { createdId ->
                sendMessageWithSession(createdId, cleaned)
            }
            return
        }
        sendMessageWithSession(existingSessionId, cleaned)
    }

    private fun sendMessageWithSession(sessionId: String, cleaned: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null, lastFailedMessage = null) }
            repository.sendMessage(
                sessionId = sessionId,
                message = cleaned,
                languagePreference = _uiState.value.selectedLanguage
            ).onSuccess { turn ->
                _uiState.update { current ->
                    current.copy(
                        isLoading = false,
                        messages = current.messages + turn.userMessage + turn.assistantMessage,
                        isEmergencyBannerVisible = turn.emergency || current.isEmergencyBannerVisible,
                        disclaimer = turn.disclaimer,
                        errorMessage = null,
                        lastFailedMessage = null
                    )
                }
            }.onFailure { err ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = err.message ?: "Unable to reach assistant.",
                        lastFailedMessage = cleaned
                    )
                }
            }
        }
    }

    fun retryLastAction() {
        val pendingText = _uiState.value.lastFailedMessage
        if (!pendingText.isNullOrBlank()) {
            sendMessage(pendingText)
        } else {
            ensureActiveSession()
        }
    }

    fun sendFeedback(messageId: String, rating: String) {
        val sessionId = _uiState.value.activeSessionId ?: return
        viewModelScope.launch {
            repository.submitFeedback(sessionId, messageId, rating)
                .onSuccess { _uiState.update { it.copy(feedbackSubmittedMessageId = messageId) } }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun deleteSession(sessionId: String) {
        viewModelScope.launch {
            repository.deleteSession(sessionId)
                .onSuccess {
                    _uiState.update { state ->
                        val nextSessions = state.sessions.filterNot { it.sessionId == sessionId }
                        val resetActive = state.activeSessionId == sessionId
                        state.copy(
                            sessions = nextSessions,
                            activeSessionId = if (resetActive) null else state.activeSessionId,
                            messages = if (resetActive) emptyList() else state.messages
                        )
                    }
                }
                .onFailure { err -> _uiState.update { it.copy(errorMessage = err.message) } }
        }
    }
}
