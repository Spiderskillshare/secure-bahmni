#!/usr/bin/env python3
"""Find the current inbox server from a small SIGNED file kept on GitHub.

The admin signs {"server": ..., "issued": ...} with the private key (admin/sign_location.py) and commits
server_location.json. The client downloads it from the raw GitHub URL and verifies the signature with the
public key it already has, so nobody who can edit the GitHub repo (or intercept the download) can redirect
students' tokens to another server. If GitHub cannot be reached, or the file is invalid/older, the last
verified server is used; if there is none, the configured fallback server ("continue the current").
"""
from __future__ import annotations
import base64, json, os, time, urllib.request
from pathlib import Path
try:
    if os.environ.get('SBAHMNI_PORTABLE_CRYPTO'):          # test switch: behave like the Android build
        raise ImportError('portable crypto forced')
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    HAVE_CRYPTOGRAPHY = True
except ImportError:            # Android APK: verification uses portable_crypto
    HAVE_CRYPTOGRAPHY = False
    import portable_crypto

    class InvalidSignature(Exception):
        pass
from secure_net import check_server_url

MAX_DOC = 64 * 1024
if HAVE_CRYPTOGRAPHY:
    _PSS = lambda: padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()


def sign_doc(private_key, server: str, issued: int | None = None) -> dict:
    payload = {'version': 1, 'server': check_server_url(server), 'issued': int(issued or time.time())}
    sig = private_key.sign(canonical(payload), _PSS(), hashes.SHA256())
    return {'payload': payload, 'signature': base64.b64encode(sig).decode()}


def verify_doc(doc, public_pem: bytes) -> dict:
    """Return the payload if the signature is valid, else raise ValueError."""
    try:
        payload = doc['payload']; sig = base64.b64decode(doc['signature'], validate=True)
        if HAVE_CRYPTOGRAPHY:
            serialization.load_pem_public_key(public_pem).verify(sig, canonical(payload), _PSS(), hashes.SHA256())
        elif not portable_crypto.rsa_pss_verify(portable_crypto.load_rsa_public(public_pem), canonical(payload), sig):
            raise InvalidSignature()
        if payload.get('version') != 1 or not isinstance(payload.get('issued'), int):
            raise ValueError('unsupported location file')
        payload['server'] = check_server_url(payload['server'])
    except (KeyError, TypeError, ValueError, InvalidSignature, AttributeError) as e:
        raise ValueError(f'invalid or unsigned server location file ({type(e).__name__})') from None
    except SystemExit as e:
        raise ValueError(f'bad server URL in location file: {e}') from None
    return payload


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith('https://'):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_doc(url: str, timeout: int = 15):
    url = check_server_url(url)
    req = urllib.request.Request(url, headers={'User-Agent': 'secure-bahmni-client', 'Cache-Control': 'no-cache'})
    with urllib.request.build_opener(_HttpsOnlyRedirect).open(req, timeout=timeout) as r:
        raw = r.read(MAX_DOC + 1)
    if len(raw) > MAX_DOC:
        raise ValueError('location file too large')
    return json.loads(raw)


def _load_cache(path: Path, public_pem: bytes):
    try:
        return verify_doc(json.loads(Path(path).read_text()), public_pem)
    except (OSError, ValueError):
        return None


def resolve_server(location_url: str, public_pem: bytes, cache_path: Path, fallback: str = '', log=print):
    """Return (server_url, source) with source in github | saved | configured. Never raises for network problems."""
    cached = _load_cache(cache_path, public_pem)
    if location_url:
        try:
            doc = fetch_doc(location_url)
            payload = verify_doc(doc, public_pem)
            if cached and payload['issued'] < cached['issued']:
                log('  (the server file on GitHub is older than the one already known: ignored)')
            else:
                try:
                    Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
                    Path(cache_path).write_text(json.dumps(doc))
                except OSError:
                    pass
                return payload['server'], 'github'
        except Exception as e:
            log(f'  (could not read the server address from GitHub: {str(e)[:120]}; using the last known one)')
    if cached:
        return cached['server'], 'saved'
    if fallback:
        return check_server_url(fallback), 'configured'
    raise SystemExit('No server address available: GitHub could not be reached and no earlier address is saved.\n'
                     'Check the internet connection and try again.')
