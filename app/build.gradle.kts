import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

val localProperties = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) {
        file.inputStream().use { load(it) }
    }
}
val configuredBaseUrl =
    (project.findProperty("NUTRICARE_BASE_URL") as? String)?.trim()
        ?: localProperties.getProperty("nutricare.baseUrl")?.trim()
        ?: error("NutriCare base URL is missing. Configure nutricare.baseUrl in local.properties")

val configuredCloudBaseUrl =
    (project.findProperty("NUTRICARE_CLOUD_BASE_URL") as? String)?.trim()
        ?: localProperties.getProperty("nutricare.cloudBaseUrl")?.trim()
        ?: "https://nutricare-main-backend.onrender.com/"

android {
    namespace = "com.example.nutricare"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.example.nutricare"
        minSdk = 24
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "BASE_URL", "\"$configuredBaseUrl\"")
    }

    buildTypes {
        create("cloudStaging") {
            initWith(getByName("release"))
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-cloud-staging"
            isDebuggable = false
            signingConfig = signingConfigs.getByName("debug")
            buildConfigField("String", "BASE_URL", "\"$configuredCloudBaseUrl\"")
            matchingFallbacks += listOf("release")
        }
        release {
            optimization {
                enable = true
                packageScope = setOf("androidx.**", "kotlin.**", "kotlinx.**")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation("androidx.compose.material:material-icons-extended")
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.retrofit)
    implementation(libs.retrofit.converter.gson)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    testImplementation(libs.junit)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.kotlinx.coroutines.test)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
     debugImplementation(platform(libs.androidx.compose.bom))
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}