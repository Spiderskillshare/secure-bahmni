#!/usr/bin/env python3
"""Minimal authenticated ciphertext inbox. Deploy behind HTTPS reverse proxy; never expose plain HTTP publicly."""
from __future__ import annotations
import hashlib, json, os, re, secrets, threading, uuid
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

MAGIC = b'SBAHMNI1\n'
ALGORITHM = 'AES-256-GCM+RSA-OAEP-SHA256'
HEADER_LIMIT = 16 * 1024           # the envelope header (everything before "ciphertext") is far smaller
CHUNK = 1024 * 1024
MIN_TOKEN = 16
UUID_PATH = re.compile(r'/v1/submissions/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})')


class Config:
    root: Path
    students: dict          # token -> student name
    admins: set
    max_bytes: int
    slots: threading.BoundedSemaphore
    lock = threading.Lock()


def load_config(env=os.environ) -> Config:
    c = Config()
    c.root = Path(env.get('SBAHMNI_STORE', './secure_store')).resolve()
    c.students = {}
    for item in env.get('SBAHMNI_STUDENT_TOKENS', '').split(','):
        if ':' in item:
            name, token = (x.strip() for x in item.split(':', 1))
            if not name or not token:
                continue
            if token in c.students:
                raise SystemExit('The same student token is used twice in SBAHMNI_STUDENT_TOKENS.')
            c.students[token] = name
    c.admins = {x.strip() for x in env.get('SBAHMNI_ADMIN_TOKENS', '').split(',') if x.strip()}
    if not c.students or not c.admins:
        raise SystemExit('Set SBAHMNI_STUDENT_TOKENS and SBAHMNI_ADMIN_TOKENS before starting.')
    if c.admins & set(c.students):
        raise SystemExit('An admin token must not also be a student token.')
    short = [t for t in list(c.students) + list(c.admins) if len(t) < MIN_TOKEN]
    if short:
        raise SystemExit(f'Every token must be at least {MIN_TOKEN} characters (use long random values).')
    # Default 256 MiB per upload (was 2 GiB held in RAM). Raise with SBAHMNI_MAX_BYTES if a real database is bigger.
    c.max_bytes = int(env.get('SBAHMNI_MAX_BYTES', str(256 * 1024 * 1024)))
    c.slots = threading.BoundedSemaphore(int(env.get('SBAHMNI_MAX_UPLOADS', '4')))
    os.umask(0o077)
    (c.root / 'submissions').mkdir(parents=True, exist_ok=True)
    return c


def _match(token: str, candidates):
    """Constant-time lookup: compare against every candidate, never short-circuit."""
    t = token.encode('utf8', 'replace'); hit = None
    for cand in candidates:
        if secrets.compare_digest(t, cand.encode('utf8', 'replace')):
            hit = cand
    return hit


def parse_header(head: bytes):
    """Validate the envelope header from the first bytes of an upload; return the dict or raise ValueError."""
    if not head.startswith(MAGIC):
        raise ValueError('payload must be encrypted before upload')
    body = head[len(MAGIC):].decode('ascii')
    i = body.find(',"ciphertext":"')
    if i < 0 or not body.startswith('{'):
        raise ValueError('invalid encrypted envelope')
    return json.loads(body[:i] + '}')


def make_handler(cfg: Config):
    class H(BaseHTTPRequestHandler):
        server_version = 'SecureBahmni/1.1'
        timeout = 120                      # socket read timeout: a stalled client cannot hold a thread forever
        def log_message(self, *a): pass

        def reply(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code); self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(b))); self.send_header('Cache-Control', 'no-store')
            self.send_header('Connection', 'close'); self.end_headers(); self.wfile.write(b)

        def drain(self, n):
            left = n if n <= 4 * cfg.max_bytes else 0      # absurd sizes: just close the connection
            try:
                while left > 0:
                    block = self.rfile.read(min(CHUNK, left))
                    if not block: break
                    left -= len(block)
            except OSError:
                pass

        def who(self):
            v = self.headers.get('Authorization', '')
            if not v.startswith('Bearer '):
                return None
            token = v[7:].strip()
            if _match(token, cfg.admins) is not None:
                return ('admin', 'admin')
            hit = _match(token, cfg.students)
            return ('student', cfg.students[hit]) if hit is not None else None

        def do_POST(self):
            who = self.who()
            if not who: return self.reply(401, {'error': 'unauthorized'})
            if who[0] != 'student': return self.reply(403, {'error': 'student role required'})
            if urlsplit(self.path).path != '/v1/submissions': return self.reply(404, {'error': 'not found'})
            try: n = int(self.headers.get('Content-Length', ''))
            except ValueError: return self.reply(411, {'error': 'Content-Length required'})
            if n < 20 or n > cfg.max_bytes:
                self.drain(n)      # read-and-discard (no RAM/disk) so the client sees the 413 instead of a broken pipe
                return self.reply(413, {'error': f'invalid upload size (max {cfg.max_bytes} bytes)'})
            if not cfg.slots.acquire(blocking=False): return self.reply(503, {'error': 'server busy, retry shortly'})
            sid = str(uuid.uuid4()); tmp = cfg.root / 'submissions' / (sid + '.part'); dest = tmp.with_suffix('.sbh')
            try:
                h = hashlib.sha256(); got = 0; head = b''
                with tmp.open('wb') as f:
                    while got < n:
                        block = self.rfile.read(min(CHUNK, n - got))
                        if not block: break
                        if len(head) < HEADER_LIMIT: head = (head + block)[:HEADER_LIMIT]
                        h.update(block); f.write(block); got += len(block)
                    f.flush(); os.fsync(f.fileno())
                if got != n:
                    tmp.unlink(missing_ok=True); return self.reply(400, {'error': 'upload truncated'})
                try:
                    e = parse_header(head)
                except (ValueError, UnicodeDecodeError) as ex:
                    tmp.unlink(missing_ok=True)       # remove BEFORE replying so nothing is left behind when the client returns
                    return self.reply(400, {'error': str(ex) if 'encrypt' in str(ex) else 'invalid encrypted envelope'})
                if e.get('version') != 1 or e.get('algorithm') != ALGORITHM:
                    tmp.unlink(missing_ok=True)
                    return self.reply(400, {'error': 'unsupported encryption envelope'})
                if e.get('student_id') != who[1]:
                    tmp.unlink(missing_ok=True)
                    return self.reply(403, {'error': 'student identity does not match authenticated account'})
                os.replace(tmp, dest)
                meta = {'submission_id': sid, 'student_id': who[1], 'uploaded_at': datetime.now(timezone.utc).isoformat(),
                        'bytes': n, 'sha256': h.hexdigest(), 'status': 'received_encrypted'}
                with cfg.lock, (cfg.root / 'manifest.jsonl').open('a', encoding='utf8') as mf:
                    mf.write(json.dumps(meta) + '\n'); mf.flush(); os.fsync(mf.fileno())
                return self.reply(201, meta)
            except OSError:
                return self.reply(507, {'error': 'server could not store the upload'})
            finally:
                cfg.slots.release()
                if tmp.exists(): tmp.unlink()

        def do_GET(self):
            who = self.who()
            if not who: return self.reply(401, {'error': 'unauthorized'})
            if who[0] != 'admin': return self.reply(403, {'error': 'admin role required'})
            path = urlsplit(self.path).path
            if path == '/v1/submissions':
                rows = []; p = cfg.root / 'manifest.jsonl'
                if p.exists(): rows = [json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]
                return self.reply(200, {'submissions': rows})
            m = UUID_PATH.fullmatch(path)
            if m:
                p = cfg.root / 'submissions' / (m.group(1) + '.sbh')
                if not p.is_file(): return self.reply(404, {'error': 'not found'})
                self.send_response(200); self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(p.stat().st_size))
                self.send_header('Content-Disposition', f'attachment; filename="{p.name}"'); self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                with p.open('rb') as f:
                    for block in iter(lambda: f.read(CHUNK), b''): self.wfile.write(block)
                return
            return self.reply(404, {'error': 'not found'})
    return H


def main():
    cfg = load_config()
    port = int(os.environ.get('SBAHMNI_PORT', '8765')); host = os.environ.get('SBAHMNI_BIND', '127.0.0.1')
    print(f'Ciphertext inbox listening on {host}:{port}; place behind an HTTPS reverse proxy for network use.')
    ThreadingHTTPServer((host, port), make_handler(cfg)).serve_forever()


if __name__ == '__main__':
    main()
