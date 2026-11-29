#!/usr/bin/env python3
"""Small shared helpers for every script that sends a bearer token to the inbox server.

* check_server_url(): the URL is parsed (not substring-matched). https is required; plain http is
  accepted only for a loopback host (localhost / 127.0.0.1 / ::1) so local testing still works.
* A no-redirect opener: urllib would otherwise follow a redirect and re-send the Authorization
  header to wherever the redirect points (possibly plain http).
* Files are streamed from / to disk, never read whole into RAM (phones have little memory).
"""
from __future__ import annotations
import hashlib, json, os, re, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

LOOPBACK = {'localhost', '127.0.0.1', '::1'}
UUID_RE = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
CHUNK = 1024 * 1024


def check_server_url(url: str) -> str:
    """Return the server URL without a trailing slash, or raise SystemExit with a clear reason."""
    url = (url or '').strip()
    u = urlsplit(url)
    try:
        host = (u.hostname or '').lower()
        u.port  # raises ValueError for a bad port
    except ValueError:
        raise SystemExit(f'Invalid server URL: {url!r}')
    if u.scheme not in ('http', 'https') or not host:
        raise SystemExit(f'Invalid server URL: {url!r} (expected https://host[:port])')
    if u.username or u.password:
        raise SystemExit('Do not put credentials in the server URL; use the token option.')
    if u.query or u.fragment:
        raise SystemExit('The server URL must not contain a query string or fragment.')
    if u.scheme == 'http' and host not in LOOPBACK:
        raise SystemExit('Server URL must use HTTPS (plain http is allowed only for localhost).')
    return url.rstrip('/')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def open_request(req: urllib.request.Request, timeout: int = 300):
    return _OPENER.open(req, timeout=timeout)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(CHUNK), b''):
            h.update(block)
    return h.hexdigest()


def upload_file(server: str, token: str, path: Path, timeout: int = 300) -> dict:
    """POST an encrypted .sbh file (streamed) and return the server's JSON receipt.

    Raises RuntimeError with a readable message on any failure."""
    server = check_server_url(server)
    path = Path(path)
    size = path.stat().st_size
    with path.open('rb') as f:
        req = urllib.request.Request(
            server + '/v1/submissions', data=f, method='POST',
            headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/octet-stream',
                     'Content-Length': str(size)})
        try:
            with open_request(req, timeout) as r:
                status, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode('utf8', 'replace')
            raise RuntimeError(f'server answered HTTP {e.code}: {detail}') from None
        except (urllib.error.URLError, OSError) as e:
            reason = getattr(e, 'reason', e)
            if isinstance(reason, (BrokenPipeError, ConnectionResetError)):
                raise RuntimeError('the server closed the connection during the upload (file too large for the server limit, '
                                   'or the upload was rejected)') from None
            raise RuntimeError(str(reason)) from None
    try:
        receipt = json.loads(body)
    except ValueError:
        raise RuntimeError(f'unexpected server reply (HTTP {status})') from None
    if status != 201 or not isinstance(receipt, dict):
        raise RuntimeError(f'unexpected server reply (HTTP {status})')
    return receipt


def receipt_matches(receipt: dict, path: Path) -> bool:
    """True when the server confirms it stored exactly the bytes we sent."""
    return (receipt.get('sha256') == sha256_file(path)
            and receipt.get('bytes') == Path(path).stat().st_size)


def restrict(path: Path, mode: int = 0o600):
    try:
        os.chmod(path, mode)
    except OSError:
        pass  # e.g. filesystems without POSIX permissions
