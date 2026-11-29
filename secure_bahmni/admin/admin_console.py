#!/usr/bin/env python3
"""Admin-only retrieval and local decryption of encrypted submissions."""
import argparse, getpass, json, os, sys, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from secure_crypto import decrypt_file
from secure_net import check_server_url, open_request, UUID_RE, CHUNK
import hashlib

HERE = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('--server', default=os.environ.get('SBAHMNI_SERVER', ''))
p.add_argument('--token', default=os.environ.get('SBAHMNI_ADMIN_TOKEN', ''))
p.add_argument('--private-key', default=str(HERE.parent / 'keys' / 'private_key.pem'))
p.add_argument('action', choices=['list', 'download', 'decrypt'])
p.add_argument('--id'); p.add_argument('--file')
p.add_argument('--out', default=str(HERE / 'decrypted'))
a = p.parse_args()

if a.action == 'download':
    if not a.id: p.error('download requires --id SUBMISSION_UUID')
    if not UUID_RE.fullmatch(a.id): p.error('--id must be a submission UUID (see: list)')
if a.action in ('list', 'download'):
    if not (a.server and a.token): raise SystemExit('Set SBAHMNI_SERVER and SBAHMNI_ADMIN_TOKEN.')
    url = check_server_url(a.server) + '/v1/submissions' + ('/' + a.id if a.action == 'download' else '')
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + a.token})
    try:
        with open_request(req, 300) as r:
            if a.action == 'list':
                print(json.dumps(json.loads(r.read()), indent=2))
            else:
                path = Path(a.out) / (a.id + '.sbh'); path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix('.sbh.part'); h = hashlib.sha256()
                with tmp.open('wb') as f:
                    for block in iter(lambda: r.read(CHUNK), b''): h.update(block); f.write(block)
                os.replace(tmp, path)
                print('Saved encrypted file:', path); print('SHA-256:', h.hexdigest(), '(compare with the manifest from: list)')
    except urllib.error.HTTPError as e:
        raise SystemExit(f'Server answered HTTP {e.code}: {e.read(500).decode("utf8", "replace")}')
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit(f'Request failed: {getattr(e, "reason", e)}')
else:
    if not a.file: raise SystemExit('--file is required')
    pw = getpass.getpass('Private-key passphrase: ').encode()
    try:
        meta = decrypt_file(Path(a.file), Path(a.private_key), pw, Path(a.out) / (Path(a.file).stem + '.db'))
    except ValueError as e:
        raise SystemExit(f'Cannot decrypt: {e}')
    print('Decrypted locally:', meta['filename'], 'student:', meta['student_id'])
