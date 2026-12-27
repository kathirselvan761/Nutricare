package com.example.nutricare.ui.doctor

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.AppLogo
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen
import com.example.nutricare.LightGreenBg
import com.example.nutricare.ui.auth.LoginUserType
import com.example.nutricare.ui.auth.UserTypeSelector

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DoctorLoginScreen(
    viewModel: DoctorPortalViewModel,
    onLoginSuccess: () -> Unit,
    onPendingApproval: (String?) -> Unit = {},
    onNavigateToRegister: () -> Unit,
    onNavigateBack: () -> Unit,
    onSelectUserType: (LoginUserType) -> Unit = {}
) {
    Scaffold(
        containerColor = LightGreenBg,
        topBar = {
            TopAppBar(
                title = { AppLogo() },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = DarkGreen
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
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 24.dp)
        ) {
            Spacer(modifier = Modifier.height(16.dp))

            Surface(color = BadgeBg, shape = RoundedCornerShape(16.dp)) {
                Text(
                    text = "DOCTOR PORTAL",
                    color = DarkGreen,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(20.dp))

            Text(
                text = "Doctor Sign In",
                fontSize = 30.sp,
                fontWeight = FontWeight.ExtraBold,
                color = DarkGreen
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = "Only admin-approved doctors can access assigned patient records.",
                fontSize = 14.sp,
                color = Color.DarkGray
            )

            Spacer(modifier = Modifier.height(24.dp))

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

            UserTypeSelector(
                selectedType = LoginUserType.DOCTOR,
                onSelectUserType = onSelectUserType
            )

            Spacer(modifier = Modifier.height(18.dp))

            Text(text = "Doctor Email", fontSize = 14.sp, fontWeight = FontWeight.Medium, color = DarkGreen)
            Spacer(modifier = Modifier.height(8.dp))
            OutlinedTextField(
                value = viewModel.emailInput,
                onValueChange = { viewModel.emailInput = it },
                placeholder = { Text("Enter doctor email", color = Color.Gray) },
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = DarkGreen,
                    unfocusedBorderColor = Color.LightGray,
                    focusedContainerColor = Color.White,
                    unfocusedContainerColor = Color.White
                ),
                singleLine = true
            )

            Spacer(modifier = Modifier.height(18.dp))

            Text(text = "Password", fontSize = 14.sp, fontWeight = FontWeight.Medium, color = DarkGreen)
            Spacer(modifier = Modifier.height(8.dp))
            OutlinedTextField(
                value = viewModel.passwordInput,
                onValueChange = { viewModel.passwordInput = it },
                placeholder = { Text("Enter password", color = Color.Gray) },
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                visualTransformation = PasswordVisualTransformation(),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = DarkGreen,
                    unfocusedBorderColor = Color.LightGray,
                    focusedContainerColor = Color.White,
                    unfocusedContainerColor = Color.White
                ),
                singleLine = true
            )

            Spacer(modifier = Modifier.height(28.dp))

            Button(
                onClick = { viewModel.login(onLoginSuccess, onPendingApproval) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(56.dp),
                colors = ButtonDefaults.buttonColors(containerColor = DarkGreen),
                shape = RoundedCornerShape(28.dp),
                enabled = !viewModel.isLoading
            ) {
                if (viewModel.isLoading) {
                    CircularProgressIndicator(color = Color.White, modifier = Modifier.size(24.dp))
                } else {
                    Text("Login as Doctor", fontSize = 16.sp, fontWeight = FontWeight.Bold, color = Color.White)
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            TextButton(
                onClick = onNavigateToRegister,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = "New doctor? Register here",
                    color = DarkGreen,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 14.sp
                )
            }
        }
    }
}
