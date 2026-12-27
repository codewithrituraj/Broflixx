plugins {
    kotlin("jvm") version "2.1.0"
    kotlin("plugin.serialization") version "2.1.0"
    application
}

group = "com.broflixx"
version = "0.1.0"

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
}

java { toolchain { languageVersion.set(JavaLanguageVersion.of(17)) } }

application { mainClass.set("com.broflixx.cloudstreambridge.MainKt") }

val cloudstreamLibraryJar = providers.gradleProperty("cloudstreamLibraryJar").orNull
if (cloudstreamLibraryJar != null) {
    dependencies { compileOnly(files(cloudstreamLibraryJar)) }
}
