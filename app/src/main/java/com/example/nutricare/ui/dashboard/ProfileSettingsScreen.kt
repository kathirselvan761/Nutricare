package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Phone
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import com.example.nutricare.ui.theme.nutriCareOutlinedTextFieldColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProfileSettingsScreen(
    dashboardViewModel: DashboardViewModel,
    onNavigateBack: () -> Unit
) {
    val user = dashboardViewModel.currentUserProfile
    val semantic = LocalNutriCareSemanticColors.current
    val scrollState = rememberScrollState()

    var showCurrentPwd by remember { mutableStateOf(false) }
    var showNewPwd by remember { mutableStateOf(false) }
    var showConfirmPwd by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        dashboardViewModel.prepareProfileSettings()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        "Profile Settings",
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent)
            )
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .verticalScroll(scrollState)
                .padding(horizontal = 20.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp)
        ) {
            // 1. Profile Information Card
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "Profile Information",
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    ProfileSettingsRow("Full Name", user?.name?.ifBlank { "Not set" } ?: "Not set")
                    ProfileSettingsRow("Registered Email (Read-only)", user?.email ?: "N/A")
                    ProfileSettingsRow(
                        label = "Registered Phone",
                        value = if (!user?.phoneNumber.isNullOrBlank()) {
                            "${user?.phoneNumber} (${if (user?.phoneVerified == true) "Verified" else "Unverified"})"
                        } else {
                            "Not added"
                        }
                    )
                    ProfileSettingsRow("Account Role", (user?.role ?: "patient").uppercase())
                }
            }

            // 2. Edit Phone Number Section
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "Edit Phone Number",
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Text(
                        text = "Enter a valid 10-digit Indian mobile number (optional +91 prefix).",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    OutlinedTextField(
                        value = dashboardViewModel.phoneInput,
                        onValueChange = { input ->
                            val filtered = input.filter { it.isDigit() || it == '+' }.take(13)
                            dashboardViewModel.phoneInput = filtered
                            dashboardViewModel.phoneError = null
                            dashboardViewModel.phoneErrorMessage = null
                            dashboardViewModel.phoneSuccessMessage = null
                        },
                        label = { Text("Phone Number") },
                        placeholder = { Text("e.g. +919876543210") },
                        leadingIcon = { Icon(Icons.Default.Phone, contentDescription = null) },
                        isError = dashboardViewModel.phoneError != null,
                        supportingText = dashboardViewModel.phoneError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = nutriCareOutlinedTextFieldColors()
                    )

                    dashboardViewModel.phoneSuccessMessage?.let { msg ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.primaryContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = msg,
                                color = MaterialTheme.colorScheme.onPrimaryContainer,
                                fontSize = 13.sp,
                                modifier = Modifier.padding(12.dp)
                            )
                        }
                    }

                    dashboardViewModel.phoneErrorMessage?.let { err ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.errorContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(12.dp)) {
                                Text(
                                    text = err,
                                    color = MaterialTheme.colorScheme.onErrorContainer,
                                    fontSize = 13.sp
                                )
                                TextButton(
                                    onClick = { dashboardViewModel.updatePhoneNumber() },
                                    contentPadding = PaddingValues(0.dp)
                                ) {
                                    Text("Retry")
                                }
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        OutlinedButton(
                            onClick = { dashboardViewModel.cancelPhoneEdit() },
                            enabled = !dashboardViewModel.isUpdatingPhone,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            Text("Cancel")
                        }
                        Button(
                            onClick = { dashboardViewModel.updatePhoneNumber() },
                            enabled = !dashboardViewModel.isUpdatingPhone,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            if (dashboardViewModel.isUpdatingPhone) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(16.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                            }
                            Text("Save Changes")
                        }
                    }
                }
            }

            // 3. Change Password Section
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        text = "Change Password",
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Text(
                        text = "Password must be 8-12 characters with uppercase, lowercase, number, special character, and no spaces.",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    OutlinedTextField(
                        value = dashboardViewModel.currentPasswordInput,
                        onValueChange = {
                            dashboardViewModel.currentPasswordInput = it
                            dashboardViewModel.currentPasswordError = null
                            dashboardViewModel.passwordErrorMessage = null
                            dashboardViewModel.passwordSuccessMessage = null
                        },
                        label = { Text("Current Password") },
                        leadingIcon = { Icon(Icons.Default.Lock, contentDescription = null) },
                        trailingIcon = {
                            TextButton(onClick = { showCurrentPwd = !showCurrentPwd }) {
                                Text(if (showCurrentPwd) "Hide" else "Show", fontSize = 12.sp)
                            }
                        },
                        visualTransformation = if (showCurrentPwd) VisualTransformation.None else PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        isError = dashboardViewModel.currentPasswordError != null,
                        supportingText = dashboardViewModel.currentPasswordError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = nutriCareOutlinedTextFieldColors()
                    )

                    OutlinedTextField(
                        value = dashboardViewModel.newPasswordInput,
                        onValueChange = {
                            dashboardViewModel.newPasswordInput = it
                            dashboardViewModel.newPasswordErrors = emptyList()
                            dashboardViewModel.passwordErrorMessage = null
                            dashboardViewModel.passwordSuccessMessage = null
                        },
                        label = { Text("New Password") },
                        leadingIcon = { Icon(Icons.Default.Lock, contentDescription = null) },
                        trailingIcon = {
                            TextButton(onClick = { showNewPwd = !showNewPwd }) {
                                Text(if (showNewPwd) "Hide" else "Show", fontSize = 12.sp)
                            }
                        },
                        visualTransformation = if (showNewPwd) VisualTransformation.None else PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        isError = dashboardViewModel.newPasswordErrors.isNotEmpty(),
                        supportingText = if (dashboardViewModel.newPasswordErrors.isNotEmpty()) {
                            {
                                Text(
                                    dashboardViewModel.newPasswordErrors.joinToString("\n"),
                                    color = MaterialTheme.colorScheme.error,
                                    fontSize = 12.sp
                                )
                            }
                        } else null,
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = nutriCareOutlinedTextFieldColors()
                    )

                    OutlinedTextField(
                        value = dashboardViewModel.confirmNewPasswordInput,
                        onValueChange = {
                            dashboardViewModel.confirmNewPasswordInput = it
                            dashboardViewModel.confirmNewPasswordError = null
                            dashboardViewModel.passwordErrorMessage = null
                            dashboardViewModel.passwordSuccessMessage = null
                        },
                        label = { Text("Confirm New Password") },
                        leadingIcon = { Icon(Icons.Default.Lock, contentDescription = null) },
                        trailingIcon = {
                            TextButton(onClick = { showConfirmPwd = !showConfirmPwd }) {
                                Text(if (showConfirmPwd) "Hide" else "Show", fontSize = 12.sp)
                            }
                        },
                        visualTransformation = if (showConfirmPwd) VisualTransformation.None else PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                        isError = dashboardViewModel.confirmNewPasswordError != null,
                        supportingText = dashboardViewModel.confirmNewPasswordError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        colors = nutriCareOutlinedTextFieldColors()
                    )

                    dashboardViewModel.passwordSuccessMessage?.let { msg ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.primaryContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = msg,
                                color = MaterialTheme.colorScheme.onPrimaryContainer,
                                fontSize = 13.sp,
                                modifier = Modifier.padding(12.dp)
                            )
                        }
                    }

                    dashboardViewModel.passwordErrorMessage?.let { err ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = semantic.warningContainer,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = err,
                                color = semantic.onWarningContainer,
                                fontSize = 13.sp,
                                modifier = Modifier.padding(12.dp)
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        OutlinedButton(
                            onClick = { dashboardViewModel.cancelPasswordChange() },
                            enabled = !dashboardViewModel.isChangingPassword,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            Text("Cancel")
                        }
                        Button(
                            onClick = { dashboardViewModel.changePassword() },
                            enabled = !dashboardViewModel.isChangingPassword,
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            if (dashboardViewModel.isChangingPassword) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(16.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                            }
                            Text("Save Changes")
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}

@Composable
private fun ProfileSettingsRow(label: String, value: String) {
    Column {
        Text(
            text = label,
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
