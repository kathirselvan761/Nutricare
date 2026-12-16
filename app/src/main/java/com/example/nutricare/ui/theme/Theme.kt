package com.example.nutricare.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.TextFieldColors
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext

private val DarkColorScheme = darkColorScheme(
    primary = NutriGreenPrimaryDark,
    onPrimary = NutriGreenOnPrimaryDark,
    primaryContainer = NutriGreenContainerDark,
    onPrimaryContainer = NutriGreenOnContainerDark,
    secondary = NutriSecondaryDark,
    onSecondary = NutriGreenOnPrimaryDark,
    secondaryContainer = NutriSurfaceVariantDark,
    onSecondaryContainer = NutriOnSurfaceDark,
    tertiary = NutriSecondaryDark,
    background = NutriBackgroundDark,
    onBackground = NutriOnSurfaceDark,
    surface = NutriSurfaceDark,
    onSurface = NutriOnSurfaceDark,
    surfaceVariant = NutriSurfaceVariantDark,
    onSurfaceVariant = NutriOnSurfaceVariantDark,
    outline = NutriOutlineDark,
    error = Color(0xFFF2B8B5),
    onError = Color(0xFF601410),
    errorContainer = ErrorContainerDark,
    onErrorContainer = OnErrorContainerDark
)

private val LightColorScheme = lightColorScheme(
    primary = NutriGreenPrimaryLight,
    onPrimary = NutriGreenOnPrimaryLight,
    primaryContainer = NutriGreenContainerLight,
    onPrimaryContainer = NutriGreenOnContainerLight,
    secondary = NutriSecondaryLight,
    onSecondary = Color.White,
    secondaryContainer = NutriSurfaceVariantLight,
    onSecondaryContainer = NutriOnSurfaceLight,
    tertiary = NutriSecondaryLight,
    background = NutriBackgroundLight,
    onBackground = NutriOnSurfaceLight,
    surface = NutriSurfaceLight,
    onSurface = NutriOnSurfaceLight,
    surfaceVariant = NutriSurfaceVariantLight,
    onSurfaceVariant = NutriOnSurfaceVariantLight,
    outline = NutriOutlineLight,
    error = Color(0xFFB3261E),
    onError = Color.White,
    errorContainer = ErrorContainerLight,
    onErrorContainer = OnErrorContainerLight
)

@Immutable
data class NutriCareSemanticColors(
    val warningContainer: Color,
    val onWarningContainer: Color,
    val successContainer: Color,
    val onSuccessContainer: Color
)

private val LightSemanticColors = NutriCareSemanticColors(
    warningContainer = WarningContainerLight,
    onWarningContainer = OnWarningContainerLight,
    successContainer = SuccessContainerLight,
    onSuccessContainer = OnSuccessContainerLight
)

private val DarkSemanticColors = NutriCareSemanticColors(
    warningContainer = WarningContainerDark,
    onWarningContainer = OnWarningContainerDark,
    successContainer = SuccessContainerDark,
    onSuccessContainer = OnSuccessContainerDark
)

val LocalNutriCareSemanticColors = staticCompositionLocalOf { LightSemanticColors }

@Composable
fun nutriCareOutlinedTextFieldColors(): TextFieldColors = OutlinedTextFieldDefaults.colors(
    focusedTextColor = MaterialTheme.colorScheme.onSurface,
    unfocusedTextColor = MaterialTheme.colorScheme.onSurface,
    disabledTextColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f),
    focusedContainerColor = MaterialTheme.colorScheme.surface,
    unfocusedContainerColor = MaterialTheme.colorScheme.surface,
    disabledContainerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
    focusedBorderColor = MaterialTheme.colorScheme.primary,
    unfocusedBorderColor = MaterialTheme.colorScheme.outline,
    focusedLabelColor = MaterialTheme.colorScheme.primary,
    unfocusedLabelColor = MaterialTheme.colorScheme.onSurfaceVariant,
    focusedPlaceholderColor = MaterialTheme.colorScheme.onSurfaceVariant,
    unfocusedPlaceholderColor = MaterialTheme.colorScheme.onSurfaceVariant,
    focusedLeadingIconColor = MaterialTheme.colorScheme.primary,
    unfocusedLeadingIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
    focusedTrailingIconColor = MaterialTheme.colorScheme.primary,
    unfocusedTrailingIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
    cursorColor = MaterialTheme.colorScheme.primary
)

@Composable
fun NutricareTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val colorScheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val context = LocalContext.current
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        darkTheme -> DarkColorScheme
        else -> LightColorScheme
    }

    val semanticColors = if (darkTheme) DarkSemanticColors else LightSemanticColors

    CompositionLocalProvider(LocalNutriCareSemanticColors provides semanticColors) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = Typography,
            content = content
        )
    }
}
