"""End-to-end tests: crypto, tamper detection, URL checks, streaming server, runner (stub collector), admin tools.
Run:  python -m unittest discover -s tests -v      (from secure_bahmni/)"""
import base64, hashlib, io, json, os, subprocess, sys, tempfile, threading, unittest, urllib.error, urllib.request
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import secure_crypto, secure_net, secure_server, secure_student, secure_location
from http.server import BaseHTTPRequestHandler

PW = b'correct horse battery'
STUDENT_TOKEN = 's' * 24
ADMIN_TOKEN = 'a' * 24


def make_keys(d: Path):
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (d / 'private_key.pem').write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(PW)))
    (d / 'public_key.pem').write_bytes(k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = Path(self.tmp.name)
        make_keys(self.d)
    def tearDown(self): self.tmp.cleanup()


class CryptoTests(Base):
    def enc(self, data=b'patient data' * 1000):
        src = self.d / 'master.db'; src.write_bytes(data)
        return data, secure_crypto.encrypt_file(src, self.d / 'public_key.pem', self.d / 'x.sbh', 'student01')
    def test_roundtrip(self):
        data, f = self.enc()
        meta = secure_crypto.decrypt_file(f, self.d / 'private_key.pem', PW, self.d / 'out.db')
        self.assertEqual((self.d / 'out.db').read_bytes(), data); self.assertEqual(meta['student_id'], 'student01')
    def test_tampered_student_id_rejected(self):          # issue 7
        _, f = self.enc(); raw = f.read_bytes(); e = json.loads(raw[9:]); e['student_id'] = 'student99'
        f.write_bytes(b'SBAHMNI1\n' + json.dumps(e).encode())
        with self.assertRaisesRegex(ValueError, 'metadata'):
            secure_crypto.decrypt_file(f, self.d / 'private_key.pem', PW, self.d / 'o.db')
    def test_tampered_filename_and_ciphertext_rejected(self):
        _, f = self.enc(); e = json.loads(f.read_bytes()[9:]); e['filename'] = 'evil.db'
        f.write_bytes(b'SBAHMNI1\n' + json.dumps(e).encode())
        with self.assertRaises(ValueError): secure_crypto.decrypt_file(f, self.d / 'private_key.pem', PW, self.d / 'o.db')
        _, f = self.enc(); e = json.loads(f.read_bytes()[9:]); c = bytearray(base64.b64decode(e['ciphertext'])); c[5] ^= 1
        e['ciphertext'] = base64.b64encode(bytes(c)).decode(); f.write_bytes(b'SBAHMNI1\n' + json.dumps(e).encode())
        with self.assertRaises(Exception): secure_crypto.decrypt_file(f, self.d / 'private_key.pem', PW, self.d / 'o.db')
    def test_ciphertext_is_last_key(self):
        _, f = self.enc(); self.assertEqual(list(json.loads(f.read_bytes()[9:]))[-1], 'ciphertext')
    def test_garbage_envelope(self):
        f = self.d / 'g.sbh'; f.write_bytes(b'SBAHMNI1\n{"version":1}')
        with self.assertRaises(ValueError): secure_crypto.decrypt_file(f, self.d / 'private_key.pem', PW, self.d / 'o.db')


class UrlTests(unittest.TestCase):
    def test_https_required(self):                          # issue 6
        ok = ['https://a.example', 'https://a.example:8443/', 'http://localhost:8765', 'http://127.0.0.1:1', 'http://[::1]:8765']
        for u in ok: secure_net.check_server_url(u)
        bad = ['http://evil.com/?localhost', 'http://evil.com/localhost', 'http://localhost.evil.com', 'http://127.0.0.1.evil.com',
               'http://evil.com#127.0.0.1', 'ftp://x.example', 'https://', '', 'http://user@localhost.evil.com', 'https://u:p@a.example']
        for u in bad:
            with self.assertRaises(SystemExit, msg=u): secure_net.check_server_url(u)


class ServerCase(Base):
    def setUp(self):
        super().setUp()
        env = {'SBAHMNI_STORE': str(self.d / 'store'), 'SBAHMNI_STUDENT_TOKENS': f'student01:{STUDENT_TOKEN},student02:{"t" * 24}',
               'SBAHMNI_ADMIN_TOKENS': ADMIN_TOKEN, 'SBAHMNI_MAX_BYTES': str(5_000_000)}
        self.cfg = secure_server.load_config(env)
        self.srv = ThreadingHTTPServer(('127.0.0.1', 0), secure_server.make_handler(self.cfg))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f'http://127.0.0.1:{self.srv.server_address[1]}'
    def tearDown(self): self.srv.shutdown(); self.srv.server_close(); super().tearDown()
    def call(self, method, path, token, data=None):
        req = urllib.request.Request(self.url + path, data=data, method=method, headers={'Authorization': 'Bearer ' + token} if token else {})
        try:
            with urllib.request.urlopen(req) as r: return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    def sbh(self, student='student01', size=2000):
        src = self.d / 'm.db'; src.write_bytes(os.urandom(size))
        return secure_crypto.encrypt_file(src, self.d / 'public_key.pem', self.d / f'{student}.sbh', student)


class ServerTests(ServerCase):
    def test_upload_list_download_decrypt(self):
        f = self.sbh(); code, body = self.call('POST', '/v1/submissions', STUDENT_TOKEN, f.read_bytes())
        self.assertEqual(code, 201); meta = json.loads(body)
        self.assertEqual(meta['sha256'], hashlib.sha256(f.read_bytes()).hexdigest())
        code, body = self.call('GET', '/v1/submissions?x=1', ADMIN_TOKEN)         # query string must not 404
        self.assertEqual(code, 200); self.assertEqual(len(json.loads(body)['submissions']), 1)
        code, body = self.call('GET', '/v1/submissions/' + meta['submission_id'], ADMIN_TOKEN)
        self.assertEqual((code, body), (200, f.read_bytes()))
        self.assertFalse(list((self.cfg.root / 'submissions').glob('*.part')))
    def test_auth_and_roles(self):
        f = self.sbh().read_bytes()
        self.assertEqual(self.call('POST', '/v1/submissions', None, f)[0], 401)
        self.assertEqual(self.call('POST', '/v1/submissions', 'x' * 24, f)[0], 401)
        self.assertEqual(self.call('POST', '/v1/submissions', ADMIN_TOKEN, f)[0], 403)
        self.assertEqual(self.call('GET', '/v1/submissions', STUDENT_TOKEN)[0], 403)
    def test_rejections_leave_nothing_behind(self):
        self.assertEqual(self.call('POST', '/v1/submissions', STUDENT_TOKEN, b'plaintext sqlite data ' * 10)[0], 400)
        self.assertEqual(self.call('POST', '/v1/submissions', STUDENT_TOKEN, os.urandom(6_000_000))[0], 413)   # over the limit
        self.assertEqual(self.call('POST', '/v1/submissions?z=1', STUDENT_TOKEN, self.sbh('student02').read_bytes())[0], 403)  # wrong identity
        self.assertEqual(self.call('POST', '/v1/submissions', STUDENT_TOKEN, b'SBAHMNI1\n{"version":1,"algorithm":"x"}' + b' ' * 50)[0], 400)
        self.assertEqual(list((self.cfg.root / 'submissions').iterdir()), [])
    def test_download_id_is_validated(self):
        self.assertEqual(self.call('GET', '/v1/submissions/../../etc/passwd', ADMIN_TOKEN)[0], 404)
    def test_config_rules(self):
        base = {'SBAHMNI_STORE': str(self.d / 's2'), 'SBAHMNI_ADMIN_TOKENS': ADMIN_TOKEN}
        for toks in ('student01:short', f'a:{"z" * 20},b:{"z" * 20}'):
            with self.assertRaises(SystemExit): secure_server.load_config({**base, 'SBAHMNI_STUDENT_TOKENS': toks})
        with self.assertRaises(SystemExit): secure_server.load_config({**base, 'SBAHMNI_STUDENT_TOKENS': f'a:{ADMIN_TOKEN}'})


class RunnerTests(ServerCase):
    """secure_student with a stub collector module (the real one needs a Bahmni server)."""
    def setUp(self):
        super().setUp()
        self.stub = types_module()
        secure_student.load_collector = lambda: self.stub
        os.environ['SBAHMNI_OUTBOX'] = str(self.d / 'outbox'); os.environ['SBAHMNI_STATE'] = str(self.d / 'state')
        os.environ.pop('SBAHMNI_LOCATION_URL', None)
        self.argv = ['--server', self.url, '--student-id', 'student01', '--token', STUDENT_TOKEN, '--public-key', str(self.d / 'public_key.pem'),
                     '--out', str(self.d / 'default_out')]
    def run_student(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err): secure_student.main(self.argv + list(extra))
            code = 0
        except SystemExit as e: code = e.code
        if isinstance(code, str): err.write(code)
        return code, out.getvalue() + err.getvalue()
    def test_custom_out_uploads_that_db_not_default(self):    # issue 3
        old = self.d / 'default_out'; old.mkdir(); (old / 'master.db').write_bytes(b'STALE OLD DB')
        code, text = self.run_student('fetch', '--base', 'https://b', '--out', str(self.d / 'mine'))
        self.assertEqual(code, 0, text)
        self.assertEqual(self.stub.calls[-1][self.stub.calls[-1].index('--out') + 1], str(self.d / 'mine'))
        got = self.decrypt_latest(); self.assertEqual(got, b'DB written to ' + str(self.d / 'mine' / 'master.db').encode())
    def test_out_equals_and_db_forms(self):
        code, text = self.run_student('fetch', f'--out={self.d / "o2"}'); self.assertEqual(code, 0, text)
        self.assertIn(str(self.d / 'o2'), self.decrypt_latest().decode())
        code, text = self.run_student('fetch', '--db', str(self.d / 'x' / 'custom.db')); self.assertEqual(code, 0, text)
        self.assertIn('custom.db', self.decrypt_latest().decode())
    def test_default_out_added(self):
        self.assertEqual(self.run_student('fetch')[0], 0)
        self.assertEqual(self.stub.calls[-1][-2:], ['--out', str(self.d / 'default_out')])
    def test_stale_db_refused(self):
        self.stub.write = False; (self.d / 'default_out').mkdir(); db = self.d / 'default_out' / 'master.db'; db.write_bytes(b'old')
        os.utime(db, (1000, 1000))
        code, text = self.run_student('fetch'); self.assertNotEqual(code, 0); self.assertIn('not modified', text)
        self.assertEqual(self.calls_to_server(), 0)
        self.assertEqual(self.run_student('--allow-unchanged', 'fetch')[0], 0)
    def test_collector_failure_means_no_upload(self):
        self.stub.rc = 2; code, text = self.run_student('fetch')
        self.assertIn('nothing was sent', str(code) + text); self.assertEqual(self.calls_to_server(), 0)
        self.stub.rc = 'message exit'; code, text = self.run_student('fetch'); self.assertNotEqual(code, 0); self.assertIn('message exit', text)
    def test_http_substring_bypass_refused_before_collection(self):   # issue 6, end to end
        self.argv[1] = 'http://evil.com/?localhost'; n = len(self.stub.calls)
        self.assertNotEqual(self.run_student('fetch')[0], 0); self.assertEqual(len(self.stub.calls), n)
    def test_missing_key_fails_before_collection(self):
        self.argv[self.argv.index('--public-key') + 1] = str(self.d / 'nokey.pem'); n = len(self.stub.calls)
        code, text = self.run_student('fetch'); self.assertNotEqual(code, 0); self.assertIn('public_key.pem', text); self.assertEqual(len(self.stub.calls), n)
    def test_outbox_cleaned_after_verified_receipt_and_kept_on_failure(self):
        self.assertEqual(self.run_student('fetch')[0], 0); self.assertEqual(list((self.d / 'outbox').glob('*.sbh')), [])
        self.argv[1] = 'http://127.0.0.1:9'          # nothing listens: upload fails, file must stay for retry
        code, text = self.run_student('fetch'); self.assertEqual(code, 5); self.assertEqual(len(list((self.d / 'outbox').glob('*.sbh'))), 1)
    def test_retry_upload_script(self):
        self.argv[1] = 'http://127.0.0.1:9'; self.run_student('fetch'); f = next((self.d / 'outbox').glob('*.sbh'))
        env = dict(os.environ, SBAHMNI_SERVER=self.url, SBAHMNI_STUDENT_TOKEN=STUDENT_TOKEN)
        r = subprocess.run([sys.executable, str(ROOT / 'retry_upload.py'), str(f)], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertFalse(f.exists())
        env['SBAHMNI_SERVER'] = 'http://evil.com/?localhost'
        r = subprocess.run([sys.executable, str(ROOT / 'retry_upload.py'), str(f)], env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertTrue(r.stderr.strip())
        env['SBAHMNI_SERVER'] = 'http://evil.com'
        r = subprocess.run([sys.executable, str(ROOT / 'retry_upload.py'), str(f)], env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn('HTTPS', r.stderr)
    def test_admin_console(self):
        self.assertEqual(self.run_student('fetch')[0], 0)
        env = dict(os.environ, SBAHMNI_SERVER=self.url, SBAHMNI_ADMIN_TOKEN=ADMIN_TOKEN)
        adm = [sys.executable, str(ROOT / 'admin' / 'admin_console.py')]
        r = subprocess.run(adm + ['download'], env=env, capture_output=True, text=True)      # previously a TypeError traceback
        self.assertNotEqual(r.returncode, 0); self.assertNotIn('Traceback', r.stderr); self.assertIn('--id', r.stderr)
        r = subprocess.run(adm + ['download', '--id', '../../x'], env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertNotIn('Traceback', r.stderr)
        sid = json.loads(subprocess.run(adm + ['list'], env=env, capture_output=True, text=True).stdout)['submissions'][0]['submission_id']
        r = subprocess.run(adm + ['download', '--id', sid, '--out', str(self.d / 'dl')], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('SHA-256', r.stdout)
    # helpers
    def calls_to_server(self): return len((self.cfg.root / 'manifest.jsonl').read_text().splitlines()) if (self.cfg.root / 'manifest.jsonl').exists() else 0
    def decrypt_latest(self):
        sid = json.loads((self.cfg.root / 'manifest.jsonl').read_text().splitlines()[-1])['submission_id']
        dst = self.d / 'dec.db'
        secure_crypto.decrypt_file(self.cfg.root / 'submissions' / (sid + '.sbh'), self.d / 'private_key.pem', PW, dst)
        return dst.read_bytes()


def types_module():
    """Stub collector: records argv, writes a 'database' where --db / --out say, can fail on demand."""
    import argparse, types
    m = types.SimpleNamespace(calls=[], rc=0, write=True)
    def main():
        m.calls.append(list(sys.argv[1:]))
        if m.rc:
            raise SystemExit(m.rc)
        ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--out', default='ward_data'); ap.add_argument('--db'); ap.add_argument('--base'); ap.add_argument('--ward'); ap.add_argument('--verify-tls', action='store_true'); ap.add_argument('--yes', action='store_true')
        a = ap.parse_args(); db = Path(a.db or Path(a.out) / 'master.db')
        if m.write:
            db.parent.mkdir(parents=True, exist_ok=True); db.write_bytes(b'DB written to ' + str(db).encode())
    m.main = main
    return m


class LocationTests(RunnerTests):
    """Signed server address on 'GitHub' (a local http server stands in for raw.githubusercontent.com)."""
    def setUp(self):
        super().setUp()
        self.priv = serialization.load_pem_private_key((self.d / 'private_key.pem').read_bytes(), PW)
        self.pub = (self.d / 'public_key.pem').read_bytes()
        self.doc = None
        outer = self
        class G(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                if outer.doc is None: self.send_response(404); self.end_headers(); return
                b = json.dumps(outer.doc).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        self.gh = ThreadingHTTPServer(('127.0.0.1', 0), G); threading.Thread(target=self.gh.serve_forever, daemon=True).start()
        self.loc = f'http://127.0.0.1:{self.gh.server_address[1]}/server_location.json'
        self.cache = self.d / 'cache.json'
    def tearDown(self): self.gh.shutdown(); self.gh.server_close(); super().tearDown()
    def resolve(self, fallback=''): return secure_location.resolve_server(self.loc, self.pub, self.cache, fallback, log=lambda *a: None)
    def test_signed_address_used_and_cached(self):
        self.doc = secure_location.sign_doc(self.priv, self.url, 1000)
        self.assertEqual(self.resolve(), (self.url, 'github'))
        self.doc = None                                            # GitHub unreachable/404 -> last known address
        self.assertEqual(self.resolve(), (self.url, 'saved'))
    def test_unsigned_or_forged_ignored_then_fallback(self):
        evil = secure_location.sign_doc(rsa.generate_private_key(public_exponent=65537, key_size=2048), 'https://evil.example', 5000)
        self.doc = evil
        self.assertEqual(self.resolve('https://fallback.example'), ('https://fallback.example', 'configured'))
        self.doc = {'payload': {'version': 1, 'server': 'https://evil.example', 'issued': 9}, 'signature': 'AAAA'}
        self.assertEqual(self.resolve('https://fallback.example')[1], 'configured')
        payload = {'version': 1, 'server': 'http://evil.com/?localhost', 'issued': 1}
        sig = self.priv.sign(secure_location.canonical(payload), secure_location._PSS(), secure_location.hashes.SHA256())
        self.doc = {'payload': payload, 'signature': base64.b64encode(sig).decode()}          # even correctly signed: must be https
        self.assertEqual(self.resolve('https://fallback.example')[1], 'configured')
        with self.assertRaises(SystemExit): self.resolve()                                    # nothing at all known
    def test_rollback_to_older_file_ignored(self):
        self.doc = secure_location.sign_doc(self.priv, self.url, 2000); self.resolve()
        self.doc = secure_location.sign_doc(self.priv, 'https://old.example', 1000)
        self.assertEqual(self.resolve(), (self.url, 'saved'))
    def test_tampered_server_field_rejected(self):
        d = secure_location.sign_doc(self.priv, 'https://good.example', 1); d['payload']['server'] = 'https://evil.example'
        with self.assertRaises(ValueError): secure_location.verify_doc(d, self.pub)
    def test_automatic_mode_end_to_end(self):
        """Student double-clicks: no arguments, only client_config.json + public key; server found via 'GitHub'."""
        self.doc = secure_location.sign_doc(self.priv, self.url, 1000)
        state = self.d / 'state'; state.mkdir(exist_ok=True)
        (state / 'client_config.json').write_text(json.dumps({'student_id': 'student01', 'token': STUDENT_TOKEN, 'location_url': self.loc,
            'bahmni_base': 'https://bahmni.local', 'ward': 'Medical Ward', 'verify_tls': True}))
        argv = ['--public-key', str(self.d / 'public_key.pem'), '--out', str(self.d / 'auto_out')]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err): secure_student.main(argv)
        call = self.stub.calls[-1]
        self.assertEqual(call[:3], ['fetch', '--base', 'https://bahmni.local']); self.assertIn('--verify-tls', call); self.assertIn('--yes', call)
        self.assertIn('(github)', out.getvalue()); self.assertIn(b'auto_out', self.decrypt_latest())
    def test_falls_back_to_saved_server_and_delivers_pending_files(self):
        self.doc = secure_location.sign_doc(self.priv, self.url, 1000)
        state = self.d / 'state'; state.mkdir(exist_ok=True)
        (state / 'client_config.json').write_text(json.dumps({'student_id': 'student01', 'token': STUDENT_TOKEN, 'location_url': self.loc, 'bahmni_base': 'https://b'}))
        argv = ['--public-key', str(self.d / 'public_key.pem'), '--out', str(self.d / 'o')]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()): secure_student.main(argv)       # caches the address
        self.doc = None; self.gh.shutdown()                                                                  # GitHub now unreachable
        (self.d / 'outbox').mkdir(exist_ok=True); pending = self.sbh(); (self.d / 'outbox' / pending.name).write_bytes(pending.read_bytes())
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()): secure_student.main(argv)
        self.assertIn('(saved)', out.getvalue()); self.assertIn('delivered', out.getvalue())
        self.assertEqual(self.calls_to_server(), 3); self.assertEqual(list((self.d / 'outbox').glob('*.sbh')), [])
        self.gh = ThreadingHTTPServer(('127.0.0.1', 0), BaseHTTPRequestHandler)   # so tearDown's shutdown has a server to stop
        threading.Thread(target=self.gh.serve_forever, daemon=True).start()
    def test_missing_settings_not_interactive_gives_plain_message(self):
        os.environ.pop('SBAHMNI_STUDENT_ID', None)
        with self.assertRaises(SystemExit) as cm: secure_student.main(['--public-key', str(self.d / 'public_key.pem')])
        self.assertIn('administrator', str(cm.exception.code))
    def test_sign_and_make_config_tools(self):
        env = dict(os.environ); out = self.d / 'server_location.json'
        r = subprocess.run([sys.executable, str(ROOT / 'admin' / 'sign_location.py'), 'https://inbox.example.org', '--private-key', str(self.d / 'private_key.pem'), '--out', str(out)],
                           input=PW.decode() + '\n', env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(secure_location.verify_doc(json.loads(out.read_text()), self.pub)['server'], 'https://inbox.example.org')
        r = subprocess.run([sys.executable, str(ROOT / 'admin' / 'make_client_config.py'), 'student01', STUDENT_TOKEN, '--location-url', self.loc, '--out', str(self.d / 'cc')],
                           capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.d / 'cc' / 'student01' / 'client_config.json').read_text())['student_id'], 'student01')


for _n in [n for n in dir(RunnerTests) if n.startswith('test_') and n not in LocationTests.__dict__]:
    setattr(LocationTests, _n, None)        # LocationTests reuses RunnerTests' helpers only; do not run its tests twice


class Static(unittest.TestCase):
    def test_all_python_compiles_and_needs_no_310_syntax(self):
        import ast
        for p in ROOT.rglob('*.py'):
            if p.name.startswith('bahmni_v3z'): continue
            ast.parse(p.read_text(), feature_version=(3, 8))

    def test_requirements_cover_imports(self):
        reqs = (ROOT / 'requirements.txt').read_text().lower()
        self.assertIn('requests', reqs); self.assertIn('cryptography', reqs)

    def test_collector_imports_and_runs_help_in_process(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('bahmni_v3z_auto25', ROOT / 'bahmni_v3z_auto25.py'); m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m); self.assertTrue(callable(m.main))
        old = sys.argv; sys.argv = ['x', 'fetch', '--help']
        try:
            with redirect_stdout(io.StringIO()) as o, self.assertRaises(SystemExit) as cm: m.main()
        finally: sys.argv = old
        self.assertEqual(cm.exception.code, 0); self.assertIn('--out', o.getvalue())


if __name__ == '__main__':
    unittest.main()
