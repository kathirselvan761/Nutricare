package com.example.nutricare.ui.auth

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.outlined.AdminPanelSettings
import androidx.compose.material.icons.outlined.MedicalServices
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.nutricare.BadgeBg
import com.example.nutricare.DarkGreen

enum class LoginUserType(
    val displayLabel: String,
    val sheetLabel: String,
    val description: String,
    val icon: ImageVector
) {
    PATIENT(
        displayLabel = "Patient",
        sheetLabel = "PATIENT",
        description = "Personal nutrition guidance & meal tracking",
        icon = Icons.Outlined.Person
    ),
    DOCTOR(
        displayLabel = "Doctor",
        sheetLabel = "DOCTOR",
        description = "Clinician portal & assigned patient reviews",
        icon = Icons.Outlined.MedicalServices
    ),
    ADMIN(
        displayLabel = "Admin",
        sheetLabel = "ADMIN",
        description = "Doctor approvals & platform administration",
        icon = Icons.Outlined.AdminPanelSettings
    )
}

@Composable
fun UserTypeSelector(
    selectedType: LoginUserType,
    onSelectUserType: (LoginUserType) -> Unit,
    modifier: Modifier = Modifier
) {
    var showBottomSheet by remember { mutableStateOf(false) }

    Column(modifier = modifier.fillMaxWidth()) {
        Text(
            text = "User Type",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
            color = DarkGreen
        )
        Spacer(modifier = Modifier.height(8.dp))
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .testTag("user_type_field")
                .clickable { showBottomSheet = true },
            shape = RoundedCornerShape(12.dp),
            color = Color.White,
            border = BorderStroke(
                width = 1.dp,
                color = if (showBottomSheet) DarkGreen else Color.LightGray
            )
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 16.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = selectedType.icon,
                    contentDescription = selectedType.displayLabel,
                    tint = DarkGreen,
                    modifier = Modifier.size(22.dp)
                )
                Spacer(modifier = Modifier.width(12.dp))
                Text(
                    text = selectedType.displayLabel,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Medium,
                    color = Color.Black,
                    modifier = Modifier.weight(1f)
                )
                Icon(
                    imageVector = Icons.Default.KeyboardArrowDown,
                    contentDescription = "Select User Type",
                    tint = DarkGreen,
                    modifier = Modifier.size(22.dp)
                )
            }
        }
    }

    if (showBottomSheet) {
        UserTypeBottomSheet(
            selectedType = selectedType,
            onSelectUserType = { chosen ->
                showBottomSheet = false
                onSelectUserType(chosen)
            },
            onDismiss = { showBottomSheet = false }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun UserTypeBottomSheet(
    selectedType: LoginUserType,
    onSelectUserType: (LoginUserType) -> Unit,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp),
        containerColor = Color.White,
        scrimColor = Color.Black.copy(alpha = 0.45f),
        dragHandle = {
            BottomSheetDefaults.DragHandle(color = Color.LightGray)
        }
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(bottom = 20.dp)
        ) {
            Text(
                text = "Select User Type",
                fontSize = 20.sp,
                fontWeight = FontWeight.Bold,
                color = DarkGreen,
                modifier = Modifier.padding(horizontal = 24.dp, vertical = 12.dp)
            )
            HorizontalDivider(color = Color(0xFFE5EAE6))

            LoginUserType.entries.forEachIndexed { index, userType ->
                val isSelected = userType == selectedType
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(if (isSelected) BadgeBg.copy(alpha = 0.45f) else Color.Transparent)
                        .clickable { onSelectUserType(userType) }
                        .padding(horizontal = 24.dp, vertical = 16.dp)
                        .testTag("user_type_option_${userType.sheetLabel}"),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = if (isSelected) DarkGreen else BadgeBg,
                        modifier = Modifier.size(42.dp)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(
                                imageVector = userType.icon,
                                contentDescription = userType.sheetLabel,
                                tint = if (isSelected) Color.White else DarkGreen,
                                modifier = Modifier.size(22.dp)
                            )
                        }
                    }
                    Spacer(modifier = Modifier.width(16.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = userType.sheetLabel,
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold,
                            color = DarkGreen
                        )
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = userType.description,
                            fontSize = 13.sp,
                            color = Color.DarkGray
                        )
                    }
                    if (isSelected) {
                        Spacer(modifier = Modifier.width(12.dp))
                        Icon(
                            imageVector = Icons.Default.CheckCircle,
                            contentDescription = "Selected",
                            tint = DarkGreen,
                            modifier = Modifier.size(22.dp)
                        )
                    }
                }
                if (index < LoginUserType.entries.lastIndex) {
                    HorizontalDivider(color = Color(0xFFE5EAE6))
                }
            }
        }
    }
}
