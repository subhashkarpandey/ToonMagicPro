[app]

title = ToonMagicPro
package.name = toonmagicpro
package.domain = org.subhashkar

source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,wav,mp3,ttf,atlas,txt

version = 0.1

requirements = python3,kivy,charset-normalizer==3.4.4
orientation = portrait
fullscreen = 0

android.permissions = INTERNET,RECORD_AUDIO,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

android.api = 33
android.minapi = 24
android.ndk = 25b
android.sdk_build_tools_version = 33.0.2
android.accept_sdk_license = True

[buildozer]

log_level = 2
warn_on_root = 1
