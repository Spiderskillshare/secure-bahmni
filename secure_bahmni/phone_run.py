#!/usr/bin/env python3
"""phone_run.py - run the whole round sheet on the phone (Termux). No computer, no network sharing.

    python3 phone_run.py                   # open the pages you already built (local server, browser opens by itself)
    python3 phone_run.py run fetch --base https://192.168.10.6 --out ~/ward_data     # download + build, then open
    python3 phone_run.py run build         # rebuild from the saved database, then open
    python3 phone_run.py serve --port 8123

How it works: the pages are served by a tiny web server that listens ONLY on this phone (127.0.0.1), so nothing leaves the phone.
Chrome opens http://127.0.0.1:8000/ -> the patient list (PHONE.html). Tapping a patient loads just that patient's page,
and each tab of it is built only when you open it, so memory and battery stay low.

One-time setup in Termux:   pkg install python
Optional (nicer):           pkg install termux-api      (opens the browser by itself and keeps the phone awake while it runs)
"""
import argparse, glob, os, shutil, socket, subprocess, sys, threading, webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from email.utils import formatdate

HERE = Path(__file__).resolve().parent


def find_script():
    env = os.environ.get("BAHMNI_SCRIPT")
    if env and Path(env).is_file():
        return Path(env)
    found = sorted(HERE.glob("bahmni_v3z_auto*.py"), key=lambda p: [int(x) if x.isdigit() else x for x in __import__("re").split(r"(\d+)", p.name)])
    return found[-1] if found else None


def find_out(arg=None):
    for c in (arg, os.environ.get("WARD_DATA"), Path.home() / "ward_data", Path.cwd() / "ward_data", HERE / "ward_data"):
        if c and (Path(c).expanduser() / "html").is_dir():
            return Path(c).expanduser().resolve()
    return None


def latest_page(out):
    """Newest built day: .../html/<day>/PHONE.html (or ALL_PATIENTS.html for older builds)."""
    best = None
    for name in ("PHONE.html", "ALL_PATIENTS.html"):
        for p in (out / "html").glob(f"*/{name}"):
            key = (p.stat().st_mtime, name == "PHONE.html")
            if best is None or key > best[0]:
                best = (key, p)
        if best:
            break
    return best[1] if best else None


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    out = Path(".")

    def log_message(self, *a):
        pass

    BLOCKED = ("master.db", "backup", "raw_spool", "secure_bahmni")

    def do_GET(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        parts = [x for x in self.path.split("?", 1)[0].split("/") if x]
        if host not in ("127.0.0.1", "localhost", "::1") or (parts and parts[0].lower().startswith(self.BLOCKED)):
            self.send_error(403)
            return
        if self.path in ("/", "/index.html"):
            page = latest_page(self.out)
            if page:
                self.send_response(302)
                self.send_header("Location", "/" + page.relative_to(self.out).as_posix().replace(" ", "%20"))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        return super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")          # always the newest build; the browser still reuses what has not changed
        super().end_headers()


def free_port(start):
    for port in range(start, start + 30):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def open_browser(url):
    for cmd in (["termux-open-url", url], ["am", "start", "-a", "android.intent.action.VIEW", "-d", url]):
        if shutil.which(cmd[0]):
            try:
                if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15).returncode == 0:
                    return True
            except (OSError, subprocess.SubprocessError):
                pass
    try:
        return webbrowser.open(url)
    except Exception:
        return False


def serve(out, port=8000, open_it=True):
    page = latest_page(out)
    if not page:
        sys.exit(f"No built pages in {out}/html yet. Run:  python3 phone_run.py run build")
    Handler.out = out
    os.chdir(out)
    port = free_port(port)
    srv = ThreadingHTTPServer(("127.0.0.1", port), lambda *a, **k: Handler(*a, directory=str(out), **k))
    url = f"http://127.0.0.1:{port}/"
    print(f"Serving {out}\n  patient list : {url}\n  (only this phone can reach it)   Ctrl+C to stop")
    if shutil.which("termux-wake-lock"):
        subprocess.run(["termux-wake-lock"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if open_it:
        threading.Timer(0.6, lambda: print("  browser opened" if open_browser(url) else f"  open Chrome and type  {url}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        if shutil.which("termux-wake-unlock"):
            subprocess.run(["termux-wake-unlock"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser(description="Round sheet on the phone: build (optional) and open.")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="open the pages already built")
    s.add_argument("--out"), s.add_argument("--port", type=int, default=8000), s.add_argument("--no-open", action="store_true")
    r = sub.add_parser("run", help="run the main script (fetch / build ...), then open the result")
    r.add_argument("--out"), r.add_argument("--port", type=int, default=8000), r.add_argument("--no-open", action="store_true")
    r.add_argument("script_args", nargs=argparse.REMAINDER, help="e.g.  fetch --base https://192.168.10.6")
    a = ap.parse_args()
    cmd = a.cmd or "serve"
    out_arg = getattr(a, "out", None)
    if cmd == "run":
        script = find_script()
        if not script:
            sys.exit("bahmni_v3z_auto*.py not found next to phone_run.py")
        args = [x for x in a.script_args if x != "--"]
        if not args:
            sys.exit("say what to run, e.g.   python3 phone_run.py run fetch --base https://192.168.10.6")
        out = Path(out_arg).expanduser() if out_arg else (Path.home() / "ward_data")
        mini = argparse.ArgumentParser(add_help=False)
        mini.add_argument("--out")
        seen, _ = mini.parse_known_args(args)             # handles  --out X  and  --out=X  like the script itself
        if seen.out:
            out = Path(seen.out).expanduser()
        env = dict(os.environ, BAHMNI_PHONE="1")
        cmdline = [sys.executable, str(script), *args] + ([] if seen.out else ["--out", str(out)])
        print("Running:", " ".join(cmdline))
        rc = subprocess.call(cmdline, env=env)
        if rc != 0:
            sys.exit(f"the build stopped with code {rc}")
        found = find_out(str(out))
        if not found:
            sys.exit("build finished but no ward_data/html folder found")
        serve(found, a.port, not a.no_open)
    else:
        out = find_out(out_arg)
        if not out:
            sys.exit("ward_data folder not found. Use  --out ~/ward_data")
        serve(out, getattr(a, "port", 8000), not getattr(a, "no_open", False))


if __name__ == "__main__":
    main()
