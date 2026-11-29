#!/usr/bin/env python3
"""Hybrid encryption: AES-256-GCM for the payload, RSA-OAEP-SHA256 for the AES key."""
from __future__ import annotations
import base64, json, os
from pathlib import Path
from typing import Optional
try:
    if os.environ.get('SBAHMNI_PORTABLE_CRYPTO'):          # test switch: behave like the Android build
        raise ImportError('portable crypto forced')
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAVE_CRYPTOGRAPHY = True
except ImportError:            # Android APK: the Rust-based 'cryptography' package cannot run there
    HAVE_CRYPTOGRAPHY = False
    import portable_crypto

MAGIC = b'SBAHMNI1\n'
ALGORITHM = 'AES-256-GCM+RSA-OAEP-SHA256'
MAX_PLAINTEXT = 2**31 - 1          # AESGCM one-shot limit of the cryptography library
if HAVE_CRYPTOGRAPHY:
    _OAEP = lambda: padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def check_public_key(pem: bytes):
    """Raise ValueError unless pem is a usable RSA public key."""
    if HAVE_CRYPTOGRAPHY:
        serialization.load_pem_public_key(pem)
    else:
        portable_crypto.load_rsa_public(pem)


def _write_private(dst: Path, data: bytes):
    """Atomic write; the file is owner-only (decrypted patient data)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + '.part')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, dst)


def encrypt_file(src: Path, public_key: Path, dst: Path, student_id: str):
    src = Path(src)
    size = src.stat().st_size
    if size > MAX_PLAINTEXT:
        raise ValueError(f'{src.name} is {size / 2**30:.1f} GiB; the encryption format supports at most 2 GiB. '
                         'Run the collector\'s "compact" command first, or split the data.')
    pem = Path(public_key).read_bytes()
    pub = serialization.load_pem_public_key(pem) if HAVE_CRYPTOGRAPHY else portable_crypto.load_rsa_public(pem)
    key = os.urandom(32)
    nonce = os.urandom(12)
    aad = json.dumps({'student_id': student_id, 'filename': src.name}, sort_keys=True).encode()
    if HAVE_CRYPTOGRAPHY:
        ciphertext = AESGCM(key).encrypt(nonce, src.read_bytes(), aad)
        wrapped = pub.encrypt(key, _OAEP())
    else:
        ciphertext = portable_crypto.aes_gcm_encrypt(key, nonce, src.read_bytes(), aad)
        wrapped = portable_crypto.rsa_oaep_encrypt(pub, key)
    # NOTE: key order matters - 'ciphertext' stays LAST so the server can validate the small header
    # without loading the whole upload into memory.
    envelope = {'version': 1, 'algorithm': ALGORITHM, 'student_id': student_id,
                'filename': src.name, 'aad': base64.b64encode(aad).decode(), 'nonce': base64.b64encode(nonce).decode(),
                'wrapped_key': base64.b64encode(wrapped).decode(), 'ciphertext': base64.b64encode(ciphertext).decode()}
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + '.part')
    tmp.write_bytes(MAGIC + json.dumps(envelope, separators=(',', ':')).encode())
    os.replace(tmp, dst)
    return dst


def decrypt_file(src: Path, private_key: Path, password: Optional[bytes], dst: Path):
    if not HAVE_CRYPTOGRAPHY:
        raise RuntimeError('Decryption needs the cryptography package (administrator computer only).')
    raw = Path(src).read_bytes()
    if not raw.startswith(MAGIC):
        raise ValueError('Not a Secure Bahmni encrypted submission')
    try:
        e = json.loads(raw[len(MAGIC):])
        if e.get('version') != 1 or e.get('algorithm') != ALGORITHM:
            raise ValueError('unsupported encryption envelope')
        aad_bytes = base64.b64decode(e['aad'], validate=True)
        aad = json.loads(aad_bytes)
        nonce = base64.b64decode(e['nonce'], validate=True)
        wrapped = base64.b64decode(e['wrapped_key'], validate=True)
        ciphertext = base64.b64decode(e['ciphertext'], validate=True)
    except (KeyError, TypeError, ValueError, AttributeError) as ex:
        raise ValueError(f'Corrupt or invalid envelope: {ex}') from None
    # The visible envelope fields are NOT protected by GCM; the AAD is. Refuse any file where they disagree,
    # so the student_id / filename we report (and any audit decision made from them) cannot be tampered with.
    if not isinstance(aad, dict) or e.get('student_id') != aad.get('student_id') or e.get('filename') != aad.get('filename'):
        raise ValueError('Envelope metadata does not match the authenticated data (file was modified)')
    if len(nonce) != 12:
        raise ValueError('Corrupt envelope: bad nonce length')
    priv = serialization.load_pem_private_key(Path(private_key).read_bytes(), password=password or None)
    key = priv.decrypt(wrapped, _OAEP())
    plain = AESGCM(key).decrypt(nonce, ciphertext, aad_bytes)
    _write_private(Path(dst), plain)
    return {'student_id': aad['student_id'], 'filename': aad['filename'], 'version': e['version'], 'algorithm': e['algorithm']}
