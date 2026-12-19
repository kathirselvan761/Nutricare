package com.example.nutricare

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.printToString
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.nutricare.chatbot.api.ChatbotApi
import com.example.nutricare.chatbot.model.ChatMessageAppendRequestDto
import com.example.nutricare.chatbot.model.ChatMessageRecordDto
import com.example.nutricare.chatbot.model.ChatMessageTurnResponseDto
import com.example.nutricare.chatbot.model.ChatSessionCreateRequestDto
import com.example.nutricare.chatbot.model.ChatSessionDetailDto
import com.example.nutricare.chatbot.model.ChatSessionInfoDto
import com.example.nutricare.chatbot.model.FeedbackCreateRequestDto
import com.example.nutricare.chatbot.model.ReadinessResponseDto
import com.example.nutricare.chatbot.repository.ChatbotRepository
import com.example.nutricare.chatbot.ui.ChatbotScreen
import com.example.nutricare.chatbot.ui.ChatbotViewModel
import com.example.nutricare.ui.theme.NutricareTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.IOException

@RunWith(AndroidJUnit4::class)
class ChatbotUiComponentTest {

    @get:Rule
    val composeRule = createComposeRule()

    private class MockChatbotApi : ChatbotApi {
        var failNextSend = false
        private var counter = 0

        override suspend fun getReadiness(): ReadinessResponseDto =
            ReadinessResponseDto(
                status = "ready",
                clinicalUseAllowed = false,
                patientFacingRagAllowed = false
            )

        override suspend fun createSession(
            bearerToken: String,
            request: ChatSessionCreateRequestDto
        ): ChatSessionInfoDto = ChatSessionInfoDto(
            sessionId = "mock-sess-1",
            ownerUserId = "mock-user-1",
            title = request.title,
            language = request.language,
            createdAtUtc = "2026-12-18T15:00:00Z",
            updatedAtUtc = "2026-12-18T15:00:00Z",
            expiresAtUtc = "2026-12-25T15:00:00Z",
            messageCount = 0
        )

        override suspend fun listSessions(bearerToken: String): List<ChatSessionInfoDto> = emptyList()

        override suspend fun getSessionDetail(bearerToken: String, sessionId: String): ChatSessionDetailDto =
            ChatSessionDetailDto(
                session = ChatSessionInfoDto(
                    sessionId = sessionId,
                    ownerUserId = "mock-user-1",
                    title = "Mock",
                    language = "auto",
                    createdAtUtc = "2026-12-18T15:00:00Z",
                    updatedAtUtc = "2026-12-18T15:00:00Z",
                    expiresAtUtc = "2026-12-25T15:00:00Z",
                    messageCount = 0
                ),
                messages = emptyList()
            )

        override suspend fun sendMessage(
            bearerToken: String,
            sessionId: String,
            request: ChatMessageAppendRequestDto
        ): ChatMessageTurnResponseDto {
            if (failNextSend) {
                failNextSend = false
                throw IOException("Simulated network error")
            }
            counter += 1
            return ChatMessageTurnResponseDto(
                sessionId = sessionId,
                userMessage = ChatMessageRecordDto(
                    messageId = "u-$counter",
                    sessionId = sessionId,
                    role = "user",
                    content = request.message,
                    detectedLanguage = "tamil",
                    intent = "diabetes_education",
                    responseType = "user_input",
                    safetyFlagged = false,
                    createdAtUtc = "2026-12-18T15:00:00Z"
                ),
                assistantMessage = ChatMessageRecordDto(
                    messageId = "a-$counter",
                    sessionId = sessionId,
                    role = "assistant",
                    content = "Mock educational reply for: ${request.message}",
                    detectedLanguage = "tamil",
                    intent = "diabetes_education",
                    responseType = "educational_guidance",
                    safetyFlagged = false,
                    createdAtUtc = "2026-12-18T15:00:01Z"
                ),
                emergency = false,
                intent = "diabetes_education",
                clinicalUseAllowed = false,
                patientFacingRagAllowed = false,
                disclaimer = "Educational prototype only (clinical_use_allowed=false)."
            )
        }

        override suspend fun deleteSession(bearerToken: String, sessionId: String) = Unit
        override suspend fun submitFeedback(bearerToken: String, request: FeedbackCreateRequestDto) = Unit
    }

    @Test
    fun mockedChatbotHandlesMultilingualInputAndRetryState() {
        val mockApi = MockChatbotApi().apply { failNextSend = true }
        val repo = ChatbotRepository(api = mockApi, tokenProvider = { "mock-bearer-token" })
        val vm = ChatbotViewModel(repo)

        composeRule.setContent {
            NutricareTheme {
                ChatbotScreen(
                    viewModel = vm,
                    onOpenHistory = {},
                    onNavigateBack = {}
                )
            }
        }

        composeRule.onNodeWithTag("chatbot_screen").assertIsDisplayed()
        composeRule.onNodeWithTag("chatbot_history").assertIsDisplayed()
        composeRule.onNodeWithTag("chatbot_message_input").assertIsDisplayed()

        // First send triggers mocked error + retry button recovery
        composeRule.onNodeWithTag("chatbot_message_input").performTextInput("சர்க்கரை நோய் என்றால் என்ன?")
        composeRule.onNodeWithTag("chatbot_send_button").performClick()

        composeRule.waitUntil(timeoutMillis = 5_000) {
            composeRule.onAllNodesWithTag("chatbot_error_message").fetchSemanticsNodes().isNotEmpty()
        }
        try {
            composeRule.onNodeWithTag("chatbot_retry_button").assertIsDisplayed().performClick()
        } catch (t: AssertionError) {
            throw AssertionError(
                t.message + "\n=== COMPOSE TREE ===\n" + composeRule.onRoot(useUnmergedTree = false).printToString(),
                t
            )
        }

        composeRule.waitUntil(timeoutMillis = 5_000) {
            composeRule.onAllNodesWithTag("chatbot_assistant_message").fetchSemanticsNodes().isNotEmpty()
        }
        composeRule.onNodeWithTag("chatbot_messages_list").performScrollToNode(hasTestTag("chatbot_user_message"))
        composeRule.onNodeWithTag("chatbot_user_message").assertIsDisplayed()
        composeRule.onNodeWithTag("chatbot_messages_list").performScrollToNode(hasTestTag("chatbot_assistant_message"))
        composeRule.onNodeWithTag("chatbot_assistant_message").assertIsDisplayed()
    }
}
