#!/usr/bin/env python3
"""Run the original collector, then automatically encrypt and submit its SQLite DB.

The collector is imported and called in-process (never launched through sys.executable), so this works
identically from source, from Termux and from a PyInstaller .exe / Linux binary.
"""
from __future__ import annotations
import argparse, importlib, importlib.util, json, os, re, sys, time
from pathlib import Path

FROZEN = bool(getattr(sys, 'frozen', False))
# Writable user data (keys/) lives beside the executable, or beside this script when run from source.
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
if not FROZEN:
    sys.path.insert(0, str(HERE))
from secure_crypto import encrypt_file
from secure_net import check_server_url, upload_file, receipt_matches, restrict
from secure_location import resolve_server

COLLECTOR_MODULE = 'bahmni_v3z_auto25'     # if the collector file is renamed, change this AND the build scripts
STUDENT_ID_RE = re.compile(r'[A-Za-z0-9._-]{1,64}')


def load_collector():
    """Import the collector. Frozen builds bundle it (PyInstaller sees the literal import below)."""
    try:
        import bahmni_v3z_auto25 as module          # noqa: F401  (literal import = PyInstaller hint)
        return module
    except ImportError:
        pass
    # Source layout fallback: newest bahmni_v3z_auto*.py next to this script, or one folder up.
    natural = lambda p: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', p.name)]
    for folder in (HERE, HERE.parent):
        found = sorted(folder.glob('bahmni_v3z_auto*.py'), key=natural)
        if found:
            spec = importlib.util.spec_from_file_location(found[-1].stem, found[-1])
            module = importlib.util.module_from_spec(spec)
            sys.modules[found[-1].stem] = module
            spec.loader.exec_module(module)
            return module
    raise SystemExit('Collector bahmni_v3z_auto*.py not found next to secure_student.py.')


def collector_paths(args, default_out):
    """Where the collector will really write: parse --out/--db the same way argparse inside it does
    (handles '--out X', '--out=X', abbreviations). Returns (args_with_out, out_dir, db_path)."""
    mini = argparse.ArgumentParser(add_help=False)
    mini.add_argument('--out'); mini.add_argument('--db')
    seen, _ = mini.parse_known_args(args)
    args = list(args)
    if seen.out is None:
        args += ['--out', str(default_out)]
    out = Path(seen.out or default_out).expanduser()
    db = Path(seen.db).expanduser() if seen.db else out / 'master.db'
    return args, out, db


def run_collector(args):
    """Run collector.main() in-process; return its exit code (0 = success)."""
    module = load_collector()
    original_hard_exit = getattr(module, 'hard_exit', None)
    if original_hard_exit:                      # the collector calls os._exit() on Ctrl+C / abort
        def hard_exit(code):
            print(f'Collector exited {code}; no upload was attempted.', file=sys.stderr, flush=True)
            original_hard_exit(code)
        module.hard_exit = hard_exit
    old_argv = sys.argv
    sys.argv = [COLLECTOR_MODULE + '.py', *args]
    try:
        module.main()
        return 0
    except SystemExit as e:
        if e.code is None or e.code == 0:
            return 0
        if isinstance(e.code, int):
            return e.code
        print(e.code, file=sys.stderr, flush=True)       # sys.exit("message")
        return 1
    finally:
        sys.argv = old_argv


def state_dir():
    return Path(os.environ.get('SBAHMNI_STATE') or Path.home() / 'ward_data' / 'secure_bahmni').expanduser()


def outbox_dir():
    return Path(os.environ.get('SBAHMNI_OUTBOX') or state_dir() / 'outbox').expanduser()


def load_config():
    """client_config.json beside the app (sent by the administrator) or in the user's state folder."""
    for f in (HERE / 'client_config.json', state_dir() / 'client_config.json'):
        try:
            return json.loads(f.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            continue
    return {}


def save_config(cfg):
    f = state_dir() / 'client_config.json'
    f.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf8') as fh:
        json.dump(cfg, fh, indent=2)


def ask(label, what):
    if not sys.stdin or not sys.stdin.isatty():
        raise SystemExit(f'{what} is missing. Ask the administrator for your client_config.json and put it next to this app.')
    return input(label).strip()


def find_public_key(explicit):
    cands = [Path(explicit).expanduser()] if explicit else [HERE / 'keys' / 'public_key.pem', HERE / 'public_key.pem']
    for c in cands:
        if c.is_file():
            return c
    raise SystemExit('The administrator\'s key file (public_key.pem) was not found.\n'
                     f'Put it in the folder "{cands[0].parent}" (see keys/README.txt).')


def send_pending(server, token, log=print):
    """Quietly retry encrypted files left from earlier failed uploads."""
    box = outbox_dir()
    for f in sorted(box.glob('*.sbh')) if box.is_dir() else []:
        try:
            receipt = upload_file(server, token, f)
            if receipt_matches(receipt, f):
                f.unlink(); log(f'  Earlier waiting upload delivered: {f.name}')
        except RuntimeError as e:
            log(f'  Earlier upload still waiting ({f.name}): will retry next time. {str(e)[:100]}'); return


def main(argv=None):
    p = argparse.ArgumentParser(description='Secure Bahmni student runner. With no options it runs the guided automatic mode.')
    p.add_argument('--server', default=os.environ.get('SBAHMNI_SERVER', ''), help='fixed server (normally NOT needed: found via GitHub)')
    p.add_argument('--student-id', default=os.environ.get('SBAHMNI_STUDENT_ID', ''))
    p.add_argument('--token', default=os.environ.get('SBAHMNI_STUDENT_TOKEN', ''))
    p.add_argument('--public-key', default=os.environ.get('SBAHMNI_PUBLIC_KEY', ''))
    p.add_argument('--out', default=str(Path.home() / 'ward_data'))
    p.add_argument('--keep-sent', action='store_true', help='keep the encrypted .sbh in the outbox after a verified upload')
    p.add_argument('--allow-unchanged', action='store_true',
                   help='upload even if the collector did not modify the database in this run (normally refused: it could be an old file)')
    p.add_argument('collector_args', nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    args = [x for x in a.collector_args if x != '--']
    cfg = load_config()
    student_id = a.student_id or cfg.get('student_id', '')
    token = a.token or cfg.get('token', '')
    if not student_id:
        student_id = ask('Your student ID (from the administrator): ', 'Student ID')
    if not token:
        token = ask('Your upload code (from the administrator): ', 'Upload code')
    if (not cfg.get('student_id') or not cfg.get('token')) and sys.stdin and sys.stdin.isatty() and not a.student_id and not a.token:
        cfg.update(student_id=student_id, token=token); save_config(cfg)
    if not STUDENT_ID_RE.fullmatch(student_id):
        raise SystemExit('Student ID may contain only letters, digits, dot, dash and underscore (max 64).')

    key_path = find_public_key(a.public_key)
    try:
        from cryptography.hazmat.primitives import serialization
        serialization.load_pem_public_key(key_path.read_bytes())
    except Exception as e:
        raise SystemExit(f'{key_path} is not a valid PEM public key: {e}')

    # ---- which server? explicit option > signed address on GitHub > last known address > configured fallback
    def pick_server():
        if a.server:
            return check_server_url(a.server), 'given on the command line'
        return resolve_server(cfg.get('location_url') or os.environ.get('SBAHMNI_LOCATION_URL', ''), key_path.read_bytes(),
                              state_dir() / 'server_location_cache.json', cfg.get('fallback_server', ''))
    server, source = pick_server()
    print(f'Server: {server}  ({source})')

    # ---- automatic mode: no collector arguments -> build the fetch command from the settings file
    if not args or args[0] == 'auto':
        base = cfg.get('bahmni_base') or ask('Bahmni address (e.g. https://192.168.10.6): ', 'Bahmni address')
        if not cfg.get('bahmni_base') and sys.stdin and sys.stdin.isatty():
            cfg['bahmni_base'] = base; save_config(cfg)
        args = ['fetch', '--base', base]
        if cfg.get('verify_tls'):
            args.append('--verify-tls')
        if cfg.get('ward'):
            args += ['--ward', cfg['ward'], '--yes']
        print('Starting the download. You will be asked for your personal Bahmni user name and password.')
    elif args[0] != 'fetch':
        raise SystemExit('Use: secure_student.py            (automatic)\n  or: secure_student.py fetch --base https://bahmni ...')

    send_pending(server, token)
    args, out_dir, db = collector_paths(args, a.out)
    started = time.time()
    before = db.stat().st_mtime if db.is_file() else None
    rc = run_collector(args)
    if rc:
        raise SystemExit(f'The download stopped (code {rc}); nothing was sent. Run the app again to continue.')
    if not db.is_file():
        raise SystemExit(f'Database not found: {db}')
    after = db.stat().st_mtime
    if not a.allow_unchanged and (after == before or after < started - 2):
        raise SystemExit(f'{db} was not modified by this run, so it may be an old database. Nothing was uploaded.\n'
                         'Check --out/--db, or add --allow-unchanged if you really want to upload it again.')

    box = outbox_dir(); box.mkdir(parents=True, exist_ok=True); restrict(box, 0o700)
    enc = box / f'{student_id}_{int(time.time())}.sbh'
    print('Encrypting and sending the data ...')
    encrypt_file(db, key_path, enc, student_id)
    restrict(enc)
    try:
        try:
            receipt = upload_file(server, token, enc)
        except RuntimeError as first:
            new_server, _ = pick_server()          # the server may have moved while we were downloading
            if new_server == server:
                raise first
            print(f'Server address changed to {new_server}; trying again there.')
            receipt = upload_file(new_server, token, enc)
    except RuntimeError as e:
        print(f'Could not send the data now. It is saved encrypted in {enc} and will be sent automatically the next time you run this app. ({e})')
        raise SystemExit(5)
    print('Data received by the server.')
    if receipt_matches(receipt, enc):
        if not a.keep_sent:
            enc.unlink()
    else:
        print(f'WARNING: the server receipt does not match the file sent; keeping {enc}. Tell the administrator.')
        raise SystemExit(6)


def run_friendly():
    """Entry point for double-click use: plain messages and a pause so the window does not vanish."""
    interactive = len(sys.argv) == 1
    code = 0
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped. Run the app again to continue where it stopped.'); code = 130
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (1 if e.code else 0)
        if isinstance(e.code, str):
            print('\n' + e.code)
    except Exception as e:                      # never show a traceback to a non-technical user
        print(f'\nSomething went wrong: {type(e).__name__}: {e}\nTell the administrator what the screen shows.'); code = 1
    else:
        print('\nFinished. You can close this window.')
    if interactive and sys.stdin and sys.stdin.isatty():
        try:
            input('\nPress Enter to close ...')
        except EOFError:
            pass
    raise SystemExit(code)


if __name__ == '__main__':
    run_friendly()
