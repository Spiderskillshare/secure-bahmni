# Build the Android APK (student app)
1. Put the student's `client_config.json` (see admin/make_client_config.py) and `keys/public_key.pem` in `secure_bahmni/` as usual.
   The APK bundles them, so build ONE APK per student (the file holds that student's upload token). Never commit them.
2. GitHub: Actions > "Build Android student APK" > Run workflow. Download artifact `SecureBahmni-student-apk`.
   Local (Linux): `bash secure_bahmni/packaging/build_android_apk.sh`
3. Install the .apk (allow "install unknown apps"). Student opens it, types personal Bahmni user name + password, taps the button.
Debug-signed APK for sideloading. Keep the screen on while it runs (the app asks Android to).
