#!/usr/bin/env python3
"""Dummy-data demonstration (no Bahmni needed): build a FICTIONAL patient database, encrypt it with the administrator's
public key and upload it with the student's own token. Uses the same encrypt/upload/server-lookup code as the real runner.
Run on a computer/Termux:  python demo_upload.py     (the Android app calls run_demo() from its 'demo' button)."""
from __future__ import annotations
import sqlite3, time
from pathlib import Path

ROWS = [('DEMO001', 'Test Patient One', 25, 'Malaria'),
        ('DEMO002', 'Test Patient Two', 34, 'Pneumonia'),
        ('DEMO003', 'Test Patient Three', 42, 'Hypertension')]


def run_demo(log=print):
    import secure_student as ss
    from secure_crypto import encrypt_file
    from secure_net import check_server_url, upload_file, receipt_matches, restrict
    from secure_location import resolve_server
    import json
    cfg = ss.load_config()
    student_id, token = cfg.get('student_id', ''), cfg.get('token', '')
    if not (student_id and token):
        lines = []
        for f in (ss.HERE / 'client_config.json', ss.state_dir() / 'client_config.json'):
            if not f.is_file():
                lines.append(f'  not found:  {f}')
                continue
            try:
                json.loads(f.read_text(encoding='utf-8-sig'))
                lines.append(f'  found but student_id/token missing: {f}')
            except ValueError as e:
                lines.append(f'  found but NOT valid JSON ({e}): {f}\n  (the file must start with {{ and end with }}; no ```json line)')
        raise SystemExit('No usable student settings (client_config.json). Looked at:\n' + '\n'.join(lines))
    if not ss.STUDENT_ID_RE.fullmatch(student_id):
        raise SystemExit('Student ID in the settings is not valid.')
    key = ss.find_public_key('')
    work = ss.state_dir() / 'demo'
    work.mkdir(parents=True, exist_ok=True)
    db = work / 'demo_patient_data.db'
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.execute('CREATE TABLE patients (patient_id TEXT, full_name TEXT, age INTEGER, diagnosis TEXT)')
    con.executemany('INSERT INTO patients VALUES (?,?,?,?)', ROWS)
    con.commit(); con.close()
    log('1. Dummy database created (3 fictional patients).')
    server, source = resolve_server(cfg.get('location_url') or '', key.read_bytes(),
                                    ss.state_dir() / 'server_location_cache.json', cfg.get('fallback_server', ''))
    log(f'   Server: {server} ({source})')
    enc = work / f'demo_{student_id}_{int(time.time())}.sbh'
    encrypt_file(db, key, enc, student_id); restrict(enc)
    log(f'2. Encrypted with the administrator public key ({enc.stat().st_size} bytes).')
    try:
        receipt = upload_file(server, token, enc)
    except RuntimeError as e:
        raise SystemExit(f'Upload failed: {e}')
    log('3. Upload accepted. Server receipt:')
    log('   ' + str(receipt))
    ok = receipt_matches(receipt, enc)
    log('4. Receipt hash matches the file sent.' if ok else '4. WARNING: receipt does not match the file sent.')
    db.unlink(missing_ok=True) if hasattr(Path, 'unlink') else None
    enc.unlink(missing_ok=True)
    return receipt


if __name__ == '__main__':
    try:
        run_demo()
    except SystemExit as e:
        print(e.code if isinstance(e.code, str) else '')
