#!/usr/bin/env python3
"""Retry a previously encrypted .sbh file without decrypting or recollecting data."""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from secure_net import check_server_url, upload_file, receipt_matches

p = argparse.ArgumentParser()
p.add_argument('file', nargs='?', help='the .sbh file (default: every .sbh in the outbox)')
p.add_argument('--server', default=os.environ.get('SBAHMNI_SERVER', ''))
p.add_argument('--token', default=os.environ.get('SBAHMNI_STUDENT_TOKEN', ''))
p.add_argument('--keep-sent', action='store_true', help='keep the file after a verified upload')
a = p.parse_args()
if not (a.server and a.token): raise SystemExit('Set SBAHMNI_SERVER and SBAHMNI_STUDENT_TOKEN.')
server = check_server_url(a.server)
box = Path(os.environ.get('SBAHMNI_OUTBOX') or Path.home() / 'ward_data' / 'secure_bahmni' / 'outbox').expanduser()
files = [Path(a.file)] if a.file else sorted(box.glob('*.sbh'))
if not files: raise SystemExit(f'No .sbh files to send (outbox: {box}).')
failed = 0
for f in files:
    try:
        with f.open('rb') as fh: ok = fh.read(9) == b'SBAHMNI1\n'
    except OSError as e:
        raise SystemExit(f'Cannot read {f}: {e}')
    if not ok: raise SystemExit(f'{f}: expected an encrypted .sbh submission file.')
    try:
        receipt = upload_file(server, a.token, f)
    except RuntimeError as e:
        print(f'FAILED {f}: {e}'); failed += 1; continue
    print(json.dumps(receipt))
    if receipt_matches(receipt, f):
        if not a.keep_sent: f.unlink(); print(f'Receipt verified; removed {f}')
    else:
        print(f'WARNING: receipt does not match {f}; file kept.'); failed += 1
raise SystemExit(5 if failed else 0)
