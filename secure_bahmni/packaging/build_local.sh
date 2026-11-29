#!/usr/bin/env bash
# Build on the target OS. PyInstaller binaries are not cross-platform. Safe to run from any folder.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ "$(uname -s)" != "Linux" ]]; then
  echo "Run the Windows build workflow on Windows, or use the GitHub Actions workflow."; exit 2
fi
python3 -m venv .build-venv
. .build-venv/bin/activate
python -m pip install --upgrade pyinstaller -r requirements.txt
# The runner imports the collector (and therefore requests/urllib3) itself: ONE binary, nothing launched via sys.executable.
pyinstaller --noconfirm --clean --onefile --name secure-bahmni-student \
  --paths . --hidden-import bahmni_v3z_auto25 --collect-data certifi secure_student.py
echo "Built: $ROOT/dist/secure-bahmni-student"
