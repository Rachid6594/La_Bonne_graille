import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Clé de signature du Play Store : android/key.properties, jamais dans git (voir mobile/README.md).
val cleSignature = Properties().apply {
    val fichier = rootProject.file("key.properties")
    if (fichier.exists()) FileInputStream(fichier).use { load(it) }
}

android {
    namespace = "app.graille.graille"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_21
        targetCompatibility = JavaVersion.VERSION_21
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "app.graille.graille"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        // MapLibre GL demande API 24+ et un JDK 21 pour compiler.
        minSdk = 24
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (cleSignature.getProperty("storeFile") != null) {
            create("release") {
                keyAlias = cleSignature.getProperty("keyAlias")
                keyPassword = cleSignature.getProperty("keyPassword")
                storeFile = file(cleSignature.getProperty("storeFile"))
                storePassword = cleSignature.getProperty("storePassword")
            }
        }
    }

    buildTypes {
        release {
            // Sans android/key.properties : clé de debug de la machine. Bien pour tester,
            // refusé par le Play Store, et un APK signé ailleurs ne peut pas le mettre à jour.
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_21
    }
}

flutter {
    source = "../.."
}
