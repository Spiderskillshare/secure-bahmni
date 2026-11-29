#!/usr/bin/env python3
"""Admin: make the ready-to-send settings file for one student.
  python admin/make_client_config.py student01 STUDENT_TOKEN --location-url https://raw.githubusercontent.com/OWNER/REPO/main/server_location.json \
      --bahmni-base https://192.168.10.6 --ward "Medical Ward" [--fallback-server https://inbox.example.org] [--verify-tls]
Send the student: the app + keys/public_key.pem + this client_config.json (it contains their token: private channel only)."""
import argparse, json, os, re
from pathlib import Path
HERE = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('student_id'); p.add_argument('token'); p.add_argument('--location-url', required=True)
p.add_argument('--bahmni-base', default=''); p.add_argument('--ward', default=''); p.add_argument('--fallback-server', default='')
p.add_argument('--verify-tls', action='store_true'); p.add_argument('--out', default=str(HERE / 'client_configs'))
a = p.parse_args()
if not re.fullmatch(r'[A-Za-z0-9._-]{1,64}', a.student_id): raise SystemExit('Student ID: letters, digits, . _ - only')
if len(a.token) < 16: raise SystemExit('Token must be at least 16 characters')
cfg = {'student_id': a.student_id, 'token': a.token, 'location_url': a.location_url, 'fallback_server': a.fallback_server,
       'bahmni_base': a.bahmni_base, 'ward': a.ward, 'verify_tls': a.verify_tls}
d = Path(a.out) / a.student_id; d.mkdir(parents=True, exist_ok=True)
f = d / 'client_config.json'; fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as fh: json.dump(cfg, fh, indent=2)
print(f'Wrote {f}')
