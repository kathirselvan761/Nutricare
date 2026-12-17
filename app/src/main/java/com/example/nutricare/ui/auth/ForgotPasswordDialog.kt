package com.example.nutricare.ui.auth

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import com.example.nutricare.ui.theme.nutriCareOutlinedTextFieldColors

@Composable
fun ForgotPasswordDialog(
    viewModel: AuthViewModel,
    onDismiss: () -> Unit
) {
    val semantic = LocalNutriCareSemanticColors.current

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = MaterialTheme.colorScheme.surface,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
        title = {
            Text("Reset Password", fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
        },
        text = {
            Column {
                Text(
                    "Enter your registered email address and we'll send you a link to reset your password.",
                    fontSize = 14.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(16.dp))

                if (viewModel.forgotError != null) {
                    Text(
                        text = viewModel.forgotError!!,
                        color = MaterialTheme.colorScheme.error,
                        fontSize = 12.sp
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                }
                if (viewModel.forgotMessage != null) {
                    Text(
                        text = viewModel.forgotMessage!!,
                        color = semantic.onSuccessContainer,
                        fontSize = 12.sp
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                }

                OutlinedTextField(
                    value = viewModel.forgotEmail,
                    onValueChange = {
                        viewModel.forgotEmail = it
                        viewModel.forgotError = null
                    },
                    placeholder = { Text("Email address") },
                    isError = viewModel.forgotError != null,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    colors = nutriCareOutlinedTextFieldColors(),
                    singleLine = true
                )
            }
        },
        confirmButton = {
            Button(
                onClick = { viewModel.sendPasswordReset {} },
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                ),
                enabled = !viewModel.forgotLoading
            ) {
                if (viewModel.forgotLoading) {
                    CircularProgressIndicator(
                        color = MaterialTheme.colorScheme.onPrimary,
                        modifier = Modifier.size(20.dp)
                    )
                } else {
                    Text("Send Reset Link")
                }
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel", color = MaterialTheme.colorScheme.primary)
            }
        },
        shape = RoundedCornerShape(16.dp)
    )
}
