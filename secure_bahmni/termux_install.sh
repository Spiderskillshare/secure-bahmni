#!/data/data/com.termux/files/usr/bin/bash
# Run from anywhere:  bash termux_install.sh   (works from the bundle folder or from secure_bahmni/)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REQ=""
for c in "$HERE/requirements-termux.txt" "$HERE/secure_bahmni/requirements-termux.txt"; do
  [ -f "$c" ] && REQ="$c" && break
done
[ -n "$REQ" ] || { echo "requirements-termux.txt not found next to this script"; exit 1; }
pkg update -y
# cryptography is installed as a prebuilt Termux package: 'pip install cryptography' usually fails to compile on a phone.
pkg install -y python python-cryptography
# Do NOT run 'pip install --upgrade pip' on Termux (it breaks the pkg-managed pip).
python -m pip install -r "$REQ" || python -m pip install --break-system-packages -r "$REQ"
python - <<'PY'
import cryptography, requests
print("OK: cryptography", cryptography.__version__, "| requests", requests.__version__)
PY
echo "Installed. Configure SBAHMNI_SERVER, SBAHMNI_STUDENT_ID and SBAHMNI_STUDENT_TOKEN, then run ./termux-launcher.sh fetch ..."
