[app]
title = China Price Pro
package.name = chinapricepro
package.domain = com.openai.userapp
source.dir = .
source.include_exts = py,kv,png,jpg,ttf,txt,md
version = 1.0.0
requirements = python3,kivy,openpyxl,reportlab,arabic-reshaper,python-bidi
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 35
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
