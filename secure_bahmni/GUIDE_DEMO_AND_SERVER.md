# Secure Bahmni: step-by-step guide (demo test + real server)

All commands run inside the `secure_bahmni` folder unless stated. Needs Python 3.8+ and `pip install -r requirements.txt`.
Tokens below are DEMO values. For real use generate long random ones (Part C, step 3).

---------------------------------------------------------------------
## PART A. Demo on one computer (no Bahmni, no phone) - 10 minutes
Goal: fictional patients -> encrypted -> server -> admin downloads -> decrypts.

1. Install:  `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt`
2. Admin keys (only once; never repeat or old data becomes unreadable):  `python3 keygen.py`
   Choose a passphrase of 12+ characters and remember it. Creates `keys/public_key.pem` and `keys/private_key.pem`.
3. Student settings file. Create `client_config.json` in this folder:
   ```json
   {"student_id": "demo01", "token": "demo-student-token-2026-xyz",
    "fallback_server": "http://127.0.0.1:8765"}
   ```
4. Terminal 1 - start the server (keep it open):
   ```bash
   export SBAHMNI_STUDENT_TOKENS="demo01:demo-student-token-2026-xyz"
   export SBAHMNI_ADMIN_TOKENS="demo-admin-token-2026-xyz"
   export SBAHMNI_STORE="$PWD/demo_inbox" SBAHMNI_BIND=127.0.0.1 SBAHMNI_PORT=8765
   python3 secure_server.py
   ```
   Expect: `Ciphertext inbox listening on 127.0.0.1:8765`.
5. Terminal 2 - student side (makes the dummy DB, encrypts, uploads):
   ```bash
   python3 demo_upload.py
   ```
   Expect 4 lines ending `Receipt hash matches the file sent.` plus a receipt with `submission_id`.
6. Terminal 2 - admin side:
   ```bash
   export SBAHMNI_SERVER=http://127.0.0.1:8765 SBAHMNI_ADMIN_TOKEN=demo-admin-token-2026-xyz
   python3 admin/admin_console.py list                       # copy the submission_id
   python3 admin/admin_console.py download --id SUBMISSION_ID
   python3 admin/admin_console.py decrypt --file admin/decrypted/SUBMISSION_ID.sbh   # asks the passphrase
   ```
7. Check the recovered records:
   ```bash
   python3 -c "import sqlite3,glob;f=sorted(glob.glob('admin/decrypted/*.db'))[-1];print(list(sqlite3.connect(f).execute('select * from patients')))"
   ```
   You should see the 3 fictional patients. Demo finished.
8. Tests (optional):  `python3 -m unittest discover -s tests -v`   (expect 32 OK)

---------------------------------------------------------------------
## PART B. Demo with the Android app (phone)
Rule: the client accepts plain http ONLY for 127.0.0.1/localhost; any other address must be https.

### B1. Build the APK
1. Put `client_config.json` (from Part A step 3) and `keys/public_key.pem` in `secure_bahmni/`.
   For USB test, `fallback_server` = `http://127.0.0.1:8765`.
2. GitHub (easiest): add repository secrets `CLIENT_CONFIG_JSON` (the file's text) and `PUBLIC_KEY_PEM`
   (public_key.pem text) -> Actions -> "Build Android student APK" -> Run workflow (30-60 min the first time)
   -> download artifact `SecureBahmni-student-apk`.
   Linux alternative: `bash packaging/build_android_apk.sh` (needs Java 17 and the Buildozer prerequisites).
3. Copy the .apk to the phone, allow "install unknown apps", install.

### B2. Test with USB (no HTTPS needed)
1. On the phone enable Developer options + USB debugging; connect USB; on the computer `adb devices` shows it.
2. Keep the Part A server running, then run:  `adb reverse tcp:8765 tcp:8765`
   (the phone's 127.0.0.1:8765 now reaches the computer's server).
3. Open the app -> tap **Send dummy test data (no Bahmni)**. Expect "Upload accepted" and a receipt.
4. On the computer run `admin_console.py list` / `download` / `decrypt` as in Part A step 6.

### B3. Test over Wi-Fi
Needs a real HTTPS address with a certificate the phone trusts (see Part C, step 5), e.g. `https://inbox.example.org`.
Set `fallback_server` to it, rebuild the APK, tap the demo button. A self-signed certificate will NOT work.

### B4. Real Bahmni run on the phone
Config must contain `bahmni_base` and `ward` (see Part C step 6). Student opens the app, types personal Bahmni
user name + password, taps **Download, encrypt and send**, keeps the screen on until "Finished".
(Termux alternative without APK: `bash termux_install.sh`, then `./termux-launcher.sh`; `python demo_upload.py` also works there.)

---------------------------------------------------------------------
## PART C. Real server (Linux VPS or hospital server)
1. Prepare:  `sudo useradd -r -m -d /srv/secure-bahmni sbahmni`; copy the `secure_bahmni` folder to
   `/srv/secure-bahmni/app`; `cd /srv/secure-bahmni && python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt`.
   Do NOT copy `private_key.pem` to the server. Keep it offline on the admin machine.
2. Keys on the admin computer: `python3 keygen.py` (Part A step 2). Back up `private_key.pem` + passphrase
   in two separate safe places. Only `public_key.pem` goes to students.
3. Tokens: one per student plus one admin token, 16+ characters, all different:
   `python3 -c "import secrets;print(secrets.token_urlsafe(32))"` (run once per token).
   Create `/etc/secure-bahmni.env` (`chmod 600`, owner root):
   ```
   SBAHMNI_STUDENT_TOKENS=student01:TOKEN1,student02:TOKEN2
   SBAHMNI_ADMIN_TOKENS=ADMINTOKEN
   SBAHMNI_STORE=/srv/secure-bahmni/inbox
   SBAHMNI_BIND=127.0.0.1
   SBAHMNI_PORT=8765
   ```
4. Run it as a service. `/etc/systemd/system/secure-bahmni.service`:
   ```
   [Unit]
   Description=Secure Bahmni ciphertext inbox
   After=network.target
   [Service]
   User=sbahmni
   EnvironmentFile=/etc/secure-bahmni.env
   ExecStart=/srv/secure-bahmni/.venv/bin/python /srv/secure-bahmni/app/secure_server.py
   Restart=on-failure
   [Install]
   WantedBy=multi-user.target
   ```
   `sudo systemctl daemon-reload && sudo systemctl enable --now secure-bahmni && sudo systemctl status secure-bahmni`
5. HTTPS: the server listens on 127.0.0.1 only; put a reverse proxy with a real certificate in front.
   Caddy example (`/etc/caddy/Caddyfile`, needs a DNS name pointing at the server; certificate is automatic):
   ```
   inbox.example.org {
       request_body { max_size 260MB }
       reverse_proxy 127.0.0.1:8765
   }
   ```
   Firewall: `sudo ufw allow 22 && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable` (never open 8765).
   Check from another machine: `curl -i https://inbox.example.org/v1/submissions` -> `401 unauthorized` is correct.
6. One settings file per student (on the admin computer):
   ```bash
   python3 admin/make_client_config.py student01 TOKEN1 \
       --location-url https://raw.githubusercontent.com/OWNER/REPO/main/server_location.json \
       --bahmni-base https://BAHMNI-HOST --ward "Medical Ward" --fallback-server https://inbox.example.org --verify-tls
   ```
   Output: `admin/client_configs/student01/client_config.json` (contains the token: send privately, never by group chat).
7. Publish / move the server address (optional, lets you move the server later without touching phones):
   `python3 admin/sign_location.py https://inbox.example.org` -> commit + push `server_location.json` to the repo root.
8. Give each student: the app (.apk, or .exe) + their `client_config.json` + `keys/public_key.pem` + `STUDENT_GUIDE.txt`.
   For the APK, build one per student (config is bundled inside).
9. Daily admin work (on the admin computer):
   ```bash
   export SBAHMNI_SERVER=https://inbox.example.org SBAHMNI_ADMIN_TOKEN=ADMINTOKEN
   python3 admin/admin_console.py list
   python3 admin/admin_console.py download --id SUBMISSION_ID
   python3 admin/admin_console.py decrypt --file admin/decrypted/SUBMISSION_ID.sbh
   ```
   Decrypted .db files hold real patient data: encrypted disk, restricted folder, delete when done.
10. Maintenance: rotate a student's token by editing `/etc/secure-bahmni.env` and `sudo systemctl restart secure-bahmni`,
    then send that student a new `client_config.json`. Back up `/srv/secure-bahmni/inbox` (it is ciphertext only).

---------------------------------------------------------------------
## Troubleshooting
| Message | Meaning / fix |
|---|---|
| `server answered HTTP 401` | wrong or missing token; the token in client_config.json must match SBAHMNI_STUDENT_TOKENS |
| `Server URL must use HTTPS` | non-localhost address using http; use https or `adb reverse` |
| `public_key.pem was not found` | put it in `keys/` beside the app (APK: bundled at build time) |
| `Connection refused` on phone | server not running, or `adb reverse` not active (re-run it after replugging USB) |
| Upload failed but data kept | the .sbh stays in the outbox and is re-sent automatically next run |
| Cannot decrypt | wrong passphrase, or file was altered/damaged |

Before real patients: written hospital authorization, individual Bahmni accounts, unique token per student (see README.md).
