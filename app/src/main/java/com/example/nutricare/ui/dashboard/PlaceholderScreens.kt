package com.example.nutricare.ui.dashboard

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GenericPlaceholderScreen(
    title: String,
    badgeText: String,
    description: String,
    icon: ImageVector,
    onNavigateBack: () -> Unit
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(imageVector = Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = MaterialTheme.colorScheme.primary)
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
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(16.dp)
            ) {
                Text(
                    text = badgeText,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp)
                )
            }

            Spacer(modifier = Modifier.height(24.dp))

            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(72.dp)
            )

            Spacer(modifier = Modifier.height(24.dp))

            Text(
                text = title,
                fontSize = 26.sp,
                fontWeight = FontWeight.ExtraBold,
                color = MaterialTheme.colorScheme.primary
            )

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = description,
                fontSize = 15.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
                lineHeight = 22.sp
            )

            Spacer(modifier = Modifier.height(32.dp))

            Button(
                onClick = onNavigateBack,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary
                ),
                shape = RoundedCornerShape(24.dp)
            ) {
                Text("Return to Dashboard", fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
fun DietSurveyPlaceholderScreen(onNavigateBack: () -> Unit) {
    GenericPlaceholderScreen(
        title = "Diet Survey",
        badgeText = "UPCOMING MODULE",
        description = "Log meal preferences, dietary restrictions, and eating habits. This survey will feed into your AI diet recommendations.",
        icon = Icons.Default.List,
        onNavigateBack = onNavigateBack
    )
}

@Composable
fun DietPlanPlaceholderScreen(onNavigateBack: () -> Unit) {
    GenericPlaceholderScreen(
        title = "My Diet Plan",
        badgeText = "AI DECISION SUPPORT",
        description = "Your customized meal guidance, meal timing suggestions, and nutrient breakdowns based on your health profile will be displayed here.",
        icon = Icons.Default.DateRange,
        onNavigateBack = onNavigateBack
    )
}

@Composable
fun DailyTrackingPlaceholderScreen(onNavigateBack: () -> Unit) {
    GenericPlaceholderScreen(
        title = "Daily Progress Tracking",
        badgeText = "PATIENT MONITORING",
        description = "Track your daily meals, water intake, physical activity, and symptom logs to monitor your health journey.",
        icon = Icons.Default.Check,
        onNavigateBack = onNavigateBack
    )
}

@Composable
fun AIChatbotPlaceholderScreen(onNavigateBack: () -> Unit) {
    GenericPlaceholderScreen(
        title = "AI Nutrition Assistant",
        badgeText = "VIRTUAL ADVISOR",
        description = "Chat with NutriCare AI assistant for instant answers regarding diet options, meal substitutions, and general nutrition guidance.",
        icon = Icons.Default.Send,
        onNavigateBack = onNavigateBack
    )
}
