#!/usr/bin/env python3
"""Admin: publish a new server address.  python admin/sign_location.py https://new-server.example.org
Writes server_location.json (signed with keys/private_key.pem). Commit and push it to GitHub; clients pick it up
automatically at their next run. Clients ignore any copy that is not signed by your key or is older."""
import argparse, getpass, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cryptography.hazmat.primitives import serialization
from secure_location import sign_doc, verify_doc
from secure_net import check_server_url

HERE = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('server'); p.add_argument('--private-key', default=str(HERE.parent / 'keys' / 'private_key.pem'))
p.add_argument('--out', default=str(HERE.parents[1] / 'server_location.json'), help='default: repository root')
a = p.parse_args()
server = check_server_url(a.server)
key = serialization.load_pem_private_key(Path(a.private_key).read_bytes(), getpass.getpass('Private-key passphrase: ').encode() or None)
out = Path(a.out); issued = int(time.time())
try:
    issued = max(issued, json.loads(out.read_text())['payload']['issued'] + 1)   # always newer than the previous file
except Exception:
    pass
doc = sign_doc(key, server, issued)
pub = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
verify_doc(doc, pub)
out.write_text(json.dumps(doc, indent=2) + '\n')
print(f'Wrote {out}\nNow commit and push it to GitHub (the raw URL must be https://raw.githubusercontent.com/OWNER/REPO/BRANCH/server_location.json).')
