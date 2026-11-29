[app]
title = Secure Bahmni Student
package.name = securebahmnistudent
package.domain = org.securebahmni
source.dir = .
source.include_exts = py,json,pem,txt
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,sqlite3,openssl,requests,urllib3,idna,certifi,charset-normalizer,cffi,cryptography
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,WAKE_LOCK
android.api = 34
android.ndk = 25b
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
