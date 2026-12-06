[app]

title = ToonMagicPro
package.name = toonmagicpro
package.domain = org.subhashkar

source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,wav,mp3,ttf,atlas,txt

version = 0.1

requirements = python3,kivy,numpy,pillow
orientation = portrait
fullscreen = 0

android.permissions = INTERNET,RECORD_AUDIO,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

android.api = 33
android.gradle_dependencies = org.jetbrains.kotlin:kotlin-stdlib-jdk8:1.8.22
android.minapi = 24
android.ndk = 25b
android.sdk_build_tools_version = 33.0.2
android.accept_sdk_license = True
p4a.branch = release-2024.01.21

[buildozer]

log_level = 2
warn_on_root = 1
