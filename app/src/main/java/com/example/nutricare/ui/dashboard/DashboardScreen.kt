package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.AppLogo
import com.example.nutricare.ui.theme.LocalNutriCareSemanticColors

enum class DashboardTab(val title: String, val icon: ImageVector) {
    HOME("Home", Icons.Default.Home),
    HEALTH_SURVEY("Health Survey", Icons.Default.Favorite),
    DIET_SURVEY("Diet Survey", Icons.Default.List),
    MY_DIET_PLAN("My Diet Plan", Icons.Default.DateRange),
    DAILY_TRACKING("Daily Tracking", Icons.Default.Check),
    AI_CHATBOT("AI Chatbot", Icons.Default.Send),
    PROFILE("Profile", Icons.Default.Person)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    dashboardViewModel: DashboardViewModel,
    onNavigateToHealthSurvey: () -> Unit,
    onNavigateToDietSurvey: () -> Unit,
    onNavigateToRecommendations: () -> Unit = {},
    onNavigateToDietPlan: () -> Unit,
    onNavigateToDailyTracking: () -> Unit,
    onNavigateToChatbot: () -> Unit,
    onNavigateToNotifications: () -> Unit,
    onLogout: () -> Unit
) {
    val user = dashboardViewModel.currentUserProfile
    val scrollState = rememberScrollState()

    LaunchedEffect(Unit) {
        dashboardViewModel.loadUserProfile()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { AppLogo() },
                actions = {
                    IconButton(onClick = onNavigateToNotifications) {
                        BadgedBox(
                            badge = {
                                Badge(containerColor = Color.Red) {
                                    Text("1", color = Color.White)
                                }
                            }
                        ) {
                            Icon(
                                imageVector = Icons.Default.Notifications,
                                contentDescription = "Notifications",
                                tint = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                    IconButton(onClick = { dashboardViewModel.logout(onLogout) }) {
                        Icon(
                            imageVector = Icons.Default.ExitToApp,
                            contentDescription = "Logout",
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
                .padding(horizontal = 20.dp)
        ) {
            Spacer(modifier = Modifier.height(8.dp))

            // Welcome Section
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(16.dp)
            ) {
                Text(
                    text = "PATIENT DASHBOARD",
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = "Welcome back,\n${user?.name?.ifBlank { "Patient" } ?: "Patient"}",
                fontSize = 28.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary,
                lineHeight = 34.sp
            )

            Spacer(modifier = Modifier.height(6.dp))

            Text(
                text = user?.email ?: "",
                fontSize = 14.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(20.dp))

            // Patient Profile Summary Card
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(20.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                    contentColor = MaterialTheme.colorScheme.onPrimaryContainer
                )
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(20.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(52.dp)
                            .clip(CircleShape)
                            .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.15f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Person,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(28.dp)
                        )
                    }

                    Spacer(modifier = Modifier.width(16.dp))

                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = user?.name?.ifBlank { "NutriCare Patient" } ?: "NutriCare Patient",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onPrimaryContainer
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "Account Role: ${user?.role?.uppercase() ?: "PATIENT"}",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.8f)
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(20.dp))

            Text(
                text = "Survey & Health Status",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )

            Spacer(modifier = Modifier.height(12.dp))

            // Health Survey Completion Status Card
            StatusCard(
                title = "Health Survey Status",
                subtitle = if (user?.healthSurveyCompleted == true) "Completed" else "Pending Completion",
                description = if (user?.healthSurveyCompleted == true)
                    "Your health conditions, medical history & metrics are recorded."
                else
                    "Please complete your health survey to receive AI decision support.",
                isCompleted = user?.healthSurveyCompleted == true,
                buttonText = if (user?.healthSurveyCompleted == true) "View / Update Survey" else "Complete Health Survey",
                onClick = onNavigateToHealthSurvey
            )

            Spacer(modifier = Modifier.height(12.dp))

            // Diet Survey Completion Status Card
            StatusCard(
                title = "Diet Survey Status",
                subtitle = if (user?.dietSurveyCompleted == true) "Completed" else "Pending Completion",
                description = if (user?.dietSurveyCompleted == true)
                    "Your dietary preferences & meal routines are logged."
                else
                    "Share your dietary habits for refined food recommendations.",
                isCompleted = user?.dietSurveyCompleted == true,
                buttonText = if (user?.dietSurveyCompleted == true) "View Diet Survey" else "Complete Diet Survey",
                onClick = onNavigateToDietSurvey
            )

            Spacer(modifier = Modifier.height(24.dp))

            Text(
                text = "Nutrition & Daily Care",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )

            Spacer(modifier = Modifier.height(12.dp))

            // Doctor-Authored Dietary Recommendations Card
            DashboardActionCard(
                title = "Doctor Dietary Recommendations",
                description = "View personalized dietary plans authored and submitted by your doctor.",
                icon = Icons.Default.List,
                containerColor = MaterialTheme.colorScheme.surface,
                onClick = onNavigateToRecommendations
            )

            Spacer(modifier = Modifier.height(12.dp))

            // My Diet Plan Card
            DashboardActionCard(
                title = "My Diet Plan",
                description = "Access personalized AI meal recommendations and daily food guidelines.",
                icon = Icons.Default.DateRange,
                containerColor = MaterialTheme.colorScheme.surface,
                onClick = onNavigateToDietPlan
            )

            Spacer(modifier = Modifier.height(12.dp))

            // Daily Progress Section
            DashboardActionCard(
                title = "Daily Progress Tracking",
                description = "Log your daily meals, hydration, and nutritional progress.",
                icon = Icons.Default.Check,
                containerColor = MaterialTheme.colorScheme.surface,
                onClick = onNavigateToDailyTracking
            )

            Spacer(modifier = Modifier.height(12.dp))

            // AI Chatbot Access Button Card
            DashboardActionCard(
                title = "AI Nutrition Assistant",
                description = "Ask questions about food options, diet plans, and health tips.",
                icon = Icons.Default.Send,
                containerColor = MaterialTheme.colorScheme.primaryContainer,
                iconTint = MaterialTheme.colorScheme.onPrimaryContainer,
                onClick = onNavigateToChatbot
            )

            Spacer(modifier = Modifier.height(24.dp))

            // Disclaimer Notice
            val semantic = LocalNutriCareSemanticColors.current
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(containerColor = semantic.warningContainer)
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Info,
                        contentDescription = "Disclaimer",
                        tint = semantic.onWarningContainer,
                        modifier = Modifier.size(24.dp)
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Text(
                        text = "NutriCare AI recommendations are provided for nutrition decision support and do not replace professional clinical medical advice.",
                        fontSize = 12.sp,
                        color = semantic.onWarningContainer,
                        lineHeight = 16.sp
                    )
                }
            }

            Spacer(modifier = Modifier.height(32.dp))
        }
    }
}

@Composable
fun StatusCard(
    title: String,
    subtitle: String,
    description: String,
    isCompleted: Boolean,
    buttonText: String,
    onClick: () -> Unit
) {
    val semantic = LocalNutriCareSemanticColors.current
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface,
            contentColor = MaterialTheme.colorScheme.onSurface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column(modifier = Modifier.padding(18.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )

                Surface(
                    color = if (isCompleted) semantic.successContainer else semantic.warningContainer,
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(
                        text = subtitle,
                        color = if (isCompleted) semantic.onSuccessContainer else semantic.onWarningContainer,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            Text(
                text = description,
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                lineHeight = 18.sp
            )

            Spacer(modifier = Modifier.height(14.dp))

            Button(
                onClick = onClick,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                ),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(text = buttonText, fontWeight = FontWeight.Bold, fontSize = 14.sp)
            }
        }
    }
}

@Composable
fun DashboardActionCard(
    title: String,
    description: String,
    icon: ImageVector,
    containerColor: Color,
    iconTint: Color = MaterialTheme.colorScheme.primary,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = containerColor,
            contentColor = MaterialTheme.colorScheme.onSurface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Row(
            modifier = Modifier.padding(18.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(44.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = iconTint,
                    modifier = Modifier.size(24.dp)
                )
            }

            Spacer(modifier = Modifier.width(14.dp))

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = title,
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = description,
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    lineHeight = 18.sp
                )
            }

            Spacer(modifier = Modifier.width(8.dp))

            Icon(
                imageVector = Icons.Default.ArrowForward,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(20.dp)
            )
        }
    }
}
