# Secure Bahmni Student Data Collection

## What it does
- Keeps the original Bahmni collector and its SQLite/HTML/Markdown/Jamovi workflows.
- Student runner executes the original `fetch`, then encrypts the complete `master.db` with AES-256-GCM. The AES key is wrapped to the administrator RSA public key (3072-bit RSA-OAEP-SHA256).
- Sends only the encrypted package to an authenticated inbox. The server rejects plaintext uploads.
- Only an admin token can list/download ciphertext. Decryption happens locally with the admin private key; the server never receives that key.

## Before real-patient use
Obtain written hospital/institutional authorization and ethics/privacy approval as applicable. Give each student a unique Bahmni account with least-privilege ward access and a unique upload token. Do not use shared Bahmni credentials. Do not send identifiable patient data to public AI services. The encrypted DB includes identifiers and raw clinical records; restrict decrypted copies, retention, backups and device access.

## Setup (Linux server)
1. `python3 -m venv .venv && . .venv/bin/activate && pip install -r secure_bahmni/requirements.txt` (needs Python 3.8+)
2. `python secure_bahmni/keygen.py`; copy `secure_bahmni/keys/public_key.pem` to each student device. Keep `private_key.pem` offline in a separately backed-up admin-only location.
3. Set environment variables (use long random values, never commit them):
   - `SBAHMNI_STUDENT_TOKENS='student01:LONG_RANDOM_TOKEN,student02:OTHER_TOKEN'`
   - `SBAHMNI_ADMIN_TOKENS='LONG_RANDOM_ADMIN_TOKEN'`
   - every token must be at least 16 characters and unique; an admin token cannot also be a student token
   - optionally `SBAHMNI_STORE=/srv/secure-bahmni/inbox`, `SBAHMNI_BIND=127.0.0.1`, `SBAHMNI_PORT=8765`, `SBAHMNI_MAX_BYTES` (per-upload limit, default 256 MiB), `SBAHMNI_MAX_UPLOADS` (parallel uploads, default 4)
4. Run `python secure_bahmni/secure_server.py`. Put it behind a maintained HTTPS reverse proxy with request-size limits, firewall, OS account isolation, encrypted disk and backups. Never expose its plain HTTP listener directly to the internet.

## Automatic mode for students without technical experience
Students need no commands or environment variables. The administrator prepares one folder per student:
1. `python admin/make_client_config.py student01 STUDENT_TOKEN --location-url https://raw.githubusercontent.com/OWNER/REPO/main/server_location.json --bahmni-base https://BAHMNI-HOST --ward "Medical Ward" --fallback-server https://inbox.example.org` creates `admin/client_configs/student01/client_config.json` (it holds the token: send it privately).
2. Send the student the app, that `client_config.json` and `keys/public_key.pem`, plus `STUDENT_GUIDE.txt`.
3. The student double-clicks the app (Windows) or runs `./termux-launcher.sh` (Android). It reads the settings, finds the server, asks only for the personal Bahmni user name and password, downloads, encrypts, uploads and delivers any earlier waiting files. If the settings file is missing and a person is at the keyboard, it asks for the student ID and code once and remembers them.

### Server location on GitHub
The client looks up the inbox server address in a small signed file in your GitHub repository, so you can move the server without touching any student device.
- Publish or change the address: `python admin/sign_location.py https://new-server.example.org` (asks for the private-key passphrase), then commit and push `server_location.json` at the repository root. The client URL is `https://raw.githubusercontent.com/OWNER/REPO/BRANCH/server_location.json` (use the raw.githubusercontent.com form).
- The file is signed with your private key and clients verify it with `public_key.pem`: anyone who can edit the repository still cannot redirect student tokens to another server. Unsigned, forged, non-https or older files are ignored.
- Order of use: signed address on GitHub (saved locally) > last verified address > `fallback_server` from the settings file ("continue the current"). If GitHub is unreachable the app keeps working with the last known address. If the server moves while a download is running, the upload is retried at the new address.
- `--server` / `SBAHMNI_SERVER` still force a fixed server for testing.

## Student (Linux or Android Termux), manual commands
Install Python, `cryptography` and `requests` (`pip install -r secure_bahmni/requirements.txt`; on Termux run `bash termux_install.sh` instead). Set `SBAHMNI_SERVER=https://your-approved-host`, `SBAHMNI_STUDENT_ID=student01`, `SBAHMNI_STUDENT_TOKEN=...`. Place the admin public key at `secure_bahmni/keys/public_key.pem`. Then:
`python secure_bahmni/secure_student.py fetch --base https://BAHMNI-HOST --ward "Medical Ward" --verify-tls`
Add the collector's normal options after `fetch`; runner options (`--server`, `--out`, `--keep-sent` ...) go BEFORE `fetch`. The runner imports the collector, so `--out`/`--db` given after `fetch` are honoured and exactly that database is uploaded. It refuses to upload a database that this run did not modify (use `--allow-unchanged` to override), and it checks the server URL and public key before the long download starts. Use a valid trusted TLS certificate; do not disable certificate verification for production.

The encrypted copy is kept in `~/ward_data/secure_bahmni/outbox` (override with `SBAHMNI_OUTBOX`) until the server's receipt (SHA-256) matches, then it is removed (`--keep-sent` keeps it). If an upload fails the `.sbh` stays there; retry with `python secure_bahmni/retry_upload.py` (all pending files) or `python secure_bahmni/retry_upload.py ~/ward_data/secure_bahmni/outbox/FILE.sbh`.

The encryption format supports databases up to 2 GiB; the server accepts 256 MiB per upload by default.

## Administrator
`SBAHMNI_SERVER` and `SBAHMNI_ADMIN_TOKEN` set in environment:
- `python secure_bahmni/admin/admin_console.py list`
- `python secure_bahmni/admin/admin_console.py download --id SUBMISSION_UUID`
- `python secure_bahmni/admin/admin_console.py decrypt --file secure_bahmni/admin/decrypted/SUBMISSION_UUID.sbh`

Decryption creates a SQLite database locally. Import/merge only after checking student identity, submission manifest, snapshot completeness, duplicate patient records and institutional authorization. The current first release uploads a complete DB snapshot, not a row-level student-specific partition; use separate hospital-authorized wards/databases if students must not see each other's data.

## Distribution
- Source: distribute the source folder plus dependency instructions through an approved private channel.
- Linux executable: `bash secure_bahmni/build_linux.sh` (works from any folder) builds ONE binary, `dist/secure-bahmni-student`, that contains the collector and `requests`. Test on each target Linux architecture.
- `secure_bahmni/` is self-contained (collector `bahmni_v3z_auto25.py` and `phone_run.py` live only there). The GitHub workflow is at the repository root, `.github/workflows/`.
- Tests: `cd secure_bahmni && python -m unittest discover -s tests -v`
- Android: use the Termux Python source runner (`bash termux_install.sh`, then `./termux-launcher.sh fetch ...`). Android does not use a normal Linux PyInstaller binary.

## Important limitations
This is a first implementation, not a production-certified clinical system. Tokens are bearer secrets and must be rotated/revoked securely. Add central identity integration, rate limiting, malware scanning, formal audit review, retention policy, monitoring and tested disaster recovery before broad deployment. Server access controls protect upload/download endpoints; they do not control which patient records a student can fetch from Bahmni. Enforce that with individual Bahmni permissions.

## Platform executables (updated)
The project now includes `.github/workflows/build-student-apps.yml` to build a Windows x64 `.exe` and Linux x64 executable on their respective operating systems, plus an Android Termux source bundle. Run the workflow manually in GitHub Actions or push a version tag (`v...`) to create downloadable artifacts. See `packaging/PLATFORMS.md`.

Android distribution is a Termux launcher/package, not an APK. This follows the Android-Termux terminal requirement. A native Android APK would require a separate Android application wrapper and is not included.
