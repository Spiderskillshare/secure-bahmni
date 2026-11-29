#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; A="$ROOT/android"
for f in secure_student.py secure_crypto.py secure_net.py secure_location.py demo_upload.py bahmni_v3z_auto25.py portable_crypto.py; do cp "$ROOT/secure_bahmni/$f" "$A/"; done
mkdir -p "$A/keys"; cp "$ROOT/secure_bahmni/keys/public_key.pem" "$A/keys/" || { echo "public_key.pem missing"; exit 1; }
cp "$ROOT/secure_bahmni/client_config.json" "$A/" || { echo "client_config.json missing"; exit 1; }
cd "$A" && pip install --upgrade buildozer cython
for i in 1 2 3 4; do
  buildozer -v android debug 2>&1 | tee -a build.log && break
  [ "$i" = 4 ] && exit 1
  echo "Build attempt $i failed (often Maven 429 rate limit); retrying in 90 s"; sleep 90
done
ls -l "$A/bin/"*.apk
