#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
# Works from the Termux bundle (launcher beside secure_bahmni/) and from the source tree (packaging/ inside secure_bahmni/).
for c in "$ROOT/secure_bahmni/secure_student.py" "$ROOT/../secure_student.py"; do
  if [ -f "$c" ]; then exec python "$c" "$@"; fi   # no cd: relative paths the student types keep working
done
echo "secure_student.py not found" >&2; exit 1
