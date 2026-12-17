package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.*
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.AppLogo
import com.example.nutricare.ui.healthsurvey.FormCard
import com.example.nutricare.ui.healthsurvey.FormLabel
import com.example.nutricare.ui.healthsurvey.FormSectionHeader

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorRegistrationScreen(
    viewModel: DoctorRegistrationViewModel,
    onNavigateBack: () -> Unit
) {
    val scrollState = rememberScrollState()
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(viewModel.successMessage) {
        viewModel.successMessage?.let { msg ->
            snackbarHostState.showSnackbar(msg)
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { AppLogo() },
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
        },
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .verticalScroll(scrollState)
                .padding(horizontal = 20.dp)
        ) {
            Spacer(modifier = Modifier.height(8.dp))

            Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "DOCTOR REGISTRATION",
                    color = MaterialTheme.colorScheme.primary,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = "Register as a Doctor",
                fontSize = 28.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Submit your credentials for administrator verification before accessing Doctor Portal features.",
                fontSize = 14.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(20.dp))

            viewModel.registeredDoctor?.let { doc ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = LocalNutriCareSemanticColors.current.successContainer)
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Text(
                            text = "Application Submitted (${doc.verificationStatus.uppercase()})",
                            fontWeight = FontWeight.Bold,
                            color = LocalNutriCareSemanticColors.current.onSuccessContainer,
                            fontSize = 15.sp
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = "Dr. ${doc.fullName ?: ""} • License: ${doc.licenseNumber ?: ""}",
                            color = MaterialTheme.colorScheme.primary,
                            fontSize = 13.sp
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "An administrator will review and approve your registration.",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            fontSize = 13.sp
                        )
                    }
                }
                Spacer(modifier = Modifier.height(16.dp))
            }

            FormSectionHeader(title = "1. Personal & Contact Details")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Full Name *")
                    OutlinedTextField(
                        value = viewModel.fullName,
                        onValueChange = {
                            viewModel.fullName = it
                            viewModel.nameError = null
                        },
                        placeholder = { Text("e.g. Dr. Asha Menon") },
                        isError = viewModel.nameError != null,
                        supportingText = viewModel.nameError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Email Address *")
                    OutlinedTextField(
                        value = viewModel.email,
                        onValueChange = {
                            viewModel.email = it
                            viewModel.emailError = null
                        },
                        placeholder = { Text("e.g. doctor@clinic.com") },
                        isError = viewModel.emailError != null,
                        supportingText = viewModel.emailError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Mobile Number (Optional, 10 digits)")
                    OutlinedTextField(
                        value = viewModel.phoneNumber,
                        onValueChange = {
                            viewModel.phoneNumber = it
                            viewModel.phoneError = null
                        },
                        placeholder = { Text("e.g. 9876543210") },
                        isError = viewModel.phoneError != null,
                        supportingText = viewModel.phoneError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            FormSectionHeader(title = "2. Medical Credentials")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Qualification *")
                    OutlinedTextField(
                        value = viewModel.qualification,
                        onValueChange = {
                            viewModel.qualification = it
                            viewModel.qualificationError = null
                        },
                        placeholder = { Text("e.g. MBBS, MD (Clinical Nutrition)") },
                        isError = viewModel.qualificationError != null,
                        supportingText = viewModel.qualificationError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Specialization *")
                    OutlinedTextField(
                        value = viewModel.specialization,
                        onValueChange = {
                            viewModel.specialization = it
                            viewModel.specializationError = null
                        },
                        placeholder = { Text("e.g. Clinical Dietetics") },
                        isError = viewModel.specializationError != null,
                        supportingText = viewModel.specializationError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Medical License Number *")
                    OutlinedTextField(
                        value = viewModel.licenseNumber,
                        onValueChange = {
                            viewModel.licenseNumber = it
                            viewModel.licenseError = null
                        },
                        placeholder = { Text("e.g. MED-2026-001") },
                        isError = viewModel.licenseError != null,
                        supportingText = viewModel.licenseError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            FormSectionHeader(title = "3. Account Password")
            FormCard {
                Column(modifier = Modifier.padding(16.dp)) {
                    FormLabel(text = "Password (8–12 chars, A-Z, a-z, 0-9, symbol) *")
                    OutlinedTextField(
                        value = viewModel.password,
                        onValueChange = {
                            viewModel.password = it
                            viewModel.passwordErrors = emptyList()
                        },
                        placeholder = { Text("Enter password") },
                        isError = viewModel.passwordErrors.isNotEmpty(),
                        supportingText = viewModel.passwordErrors.takeIf { it.isNotEmpty() }?.let { errs ->
                            {
                                Column {
                                    errs.forEach { err ->
                                        Text("• $err", color = MaterialTheme.colorScheme.error, fontSize = 12.sp)
                                    }
                                }
                            }
                        },
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )

                    Spacer(modifier = Modifier.height(14.dp))

                    FormLabel(text = "Confirm Password *")
                    OutlinedTextField(
                        value = viewModel.confirmPassword,
                        onValueChange = {
                            viewModel.confirmPassword = it
                            viewModel.confirmPasswordError = null
                        },
                        placeholder = { Text("Re-enter password") },
                        isError = viewModel.confirmPasswordError != null,
                        supportingText = viewModel.confirmPasswordError?.let { err ->
                            { Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp) }
                        },
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        singleLine = true
                    )
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            viewModel.errorMessage?.let { err ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(
                        text = err,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        fontSize = 14.sp,
                        modifier = Modifier.padding(14.dp)
                    )
                }
                Spacer(modifier = Modifier.height(16.dp))
            }

            Button(
                onClick = { viewModel.registerDoctor() },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(56.dp),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary, contentColor = MaterialTheme.colorScheme.onPrimary),
                shape = RoundedCornerShape(28.dp),
                enabled = !viewModel.isLoading
            ) {
                if (viewModel.isLoading) {
                    CircularProgressIndicator(color = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(24.dp))
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(imageVector = Icons.Default.Check, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Submit Doctor Registration", fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}
