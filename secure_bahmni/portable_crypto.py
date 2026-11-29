#!/usr/bin/env python3
"""Crypto for platforms where the 'cryptography' package cannot be installed (the Android APK).

Only what the STUDENT side needs: read an RSA public key, RSA-OAEP-SHA256 encrypt, RSA-PSS-SHA256 verify,
AES-256-GCM encrypt. Output is byte-for-byte compatible with the 'cryptography' package, so the administrator
decrypts it with the normal tools. AES-GCM uses Android's own javax.crypto (via pyjnius) when available and is
self-tested before use; otherwise a built-in pure-Python AES-GCM is used (correct but slow)."""
from __future__ import annotations
import base64, hashlib, hmac, os, struct, sys

_H = hashlib.sha256
HLEN = 32


# ------------------------------------------------------------------ RSA public key (PEM -> n, e)
def _tlv(b: bytes, i: int):
    tag = b[i]; ln = b[i + 1]; i += 2
    if ln & 0x80:
        k = ln & 0x7F
        if k == 0 or k > 4:
            raise ValueError('bad DER length')
        ln = int.from_bytes(b[i:i + k], 'big'); i += k
    if i + ln > len(b):
        raise ValueError('truncated DER')
    return tag, i, i + ln


def load_rsa_public(pem: bytes):
    text = pem.decode('ascii', 'replace')
    if '-----BEGIN PUBLIC KEY-----' in text:
        label = 'PUBLIC KEY'
    elif '-----BEGIN RSA PUBLIC KEY-----' in text:
        label = 'RSA PUBLIC KEY'
    else:
        raise ValueError('not an RSA public key in PEM format')
    body = text.split(f'-----BEGIN {label}-----', 1)[1].split(f'-----END {label}-----', 1)[0]
    der = base64.b64decode(''.join(body.split()), validate=True)
    tag, s, e = _tlv(der, 0)
    if tag != 0x30:
        raise ValueError('bad key structure')
    if label == 'PUBLIC KEY':
        t1, s1, e1 = _tlv(der, s)                       # AlgorithmIdentifier
        if t1 != 0x30 or der[s1:e1][:11] != bytes.fromhex('06092a864886f70d0101010500')[:11]:
            raise ValueError('key is not an RSA key')
        t2, s2, e2 = _tlv(der, e1)                      # BIT STRING
        if t2 != 0x03 or der[s2] != 0:
            raise ValueError('bad key structure')
        der = der[s2 + 1:e2]
        tag, s, e = _tlv(der, 0)
        if tag != 0x30:
            raise ValueError('bad key structure')
    t, a, b = _tlv(der, s)
    if t != 0x02:
        raise ValueError('bad modulus')
    n = int.from_bytes(der[a:b], 'big')
    t, a2, b2 = _tlv(der, b)
    if t != 0x02:
        raise ValueError('bad exponent')
    ex = int.from_bytes(der[a2:b2], 'big')
    if n.bit_length() < 2048 or ex < 3 or ex % 2 == 0:
        raise ValueError('unsuitable RSA key (needs at least 2048 bits)')
    return n, ex


def _mgf1(seed: bytes, length: int) -> bytes:
    out = b''.join(_H(seed + struct.pack('>I', c)).digest() for c in range((length + HLEN - 1) // HLEN))
    return out[:length]


def _xor(a: bytes, b: bytes) -> bytes:
    return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big')


def rsa_oaep_encrypt(pub, msg: bytes) -> bytes:
    """RSAES-OAEP, SHA-256, MGF1-SHA-256, empty label (same as cryptography's OAEP(MGF1(SHA256), SHA256, None))."""
    n, e = pub
    k = (n.bit_length() + 7) // 8
    if len(msg) > k - 2 * HLEN - 2:
        raise ValueError('message too long for RSA key')
    db = _H(b'').digest() + b'\x00' * (k - len(msg) - 2 * HLEN - 2) + b'\x01' + msg
    seed = os.urandom(HLEN)
    masked_db = _xor(db, _mgf1(seed, k - HLEN - 1))
    masked_seed = _xor(seed, _mgf1(masked_db, HLEN))
    em = b'\x00' + masked_seed + masked_db
    return pow(int.from_bytes(em, 'big'), e, n).to_bytes(k, 'big')


def rsa_pss_verify(pub, msg: bytes, sig: bytes) -> bool:
    """RSASSA-PSS, SHA-256, MGF1-SHA-256, maximum salt length (same as cryptography's PSS.MAX_LENGTH)."""
    n, e = pub
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    s = int.from_bytes(sig, 'big')
    if s >= n:
        return False
    em_bits = n.bit_length() - 1
    em_len = (em_bits + 7) // 8
    try:
        em = pow(s, e, n).to_bytes(em_len, 'big')
    except OverflowError:
        return False
    if em_len < HLEN + 2 or em[-1] != 0xBC:
        return False
    masked_db, h = em[:em_len - HLEN - 1], em[em_len - HLEN - 1:-1]
    zero_bits = 8 * em_len - em_bits
    if zero_bits and masked_db[0] >> (8 - zero_bits):
        return False
    db = bytearray(_xor(masked_db, _mgf1(h, em_len - HLEN - 1)))
    if zero_bits:
        db[0] &= 0xFF >> zero_bits
    salt_len = em_len - HLEN - 2
    pad = em_len - HLEN - salt_len - 2
    if any(db[:pad]) or db[pad] != 1:
        return False
    salt = bytes(db[pad + 1:])
    return hmac.compare_digest(_H(b'\x00' * 8 + _H(msg).digest() + salt).digest(), h)


# ------------------------------------------------------------------ pure-Python AES-256-GCM (fallback, slow)
def _build_aes():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= (q << 1) & 0xFF; q ^= (q << 2) & 0xFF; q ^= (q << 4) & 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q
        for sh in (1, 2, 3, 4):
            x ^= ((q << sh) | (q >> (8 - sh))) & 0xFF
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    def mul2(a): return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
    t0 = [((mul2(s) << 24) | (s << 16) | (s << 8) | (mul2(s) ^ s)) for s in sbox]
    ror = lambda w, n: ((w >> n) | (w << (32 - n))) & 0xFFFFFFFF
    return sbox, t0, [ror(w, 8) for w in t0], [ror(w, 16) for w in t0], [ror(w, 24) for w in t0]


_SBOX = _T0 = _T1 = _T2 = _T3 = None


def _expand_key(key: bytes):
    global _SBOX, _T0, _T1, _T2, _T3
    if _SBOX is None:
        _SBOX, _T0, _T1, _T2, _T3 = _build_aes()
    sb = _SBOX
    w = list(struct.unpack('>8I', key))
    rcon = 1
    for i in range(8, 60):
        t = w[i - 1]
        if i % 8 == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (sb[t >> 24] << 24) | (sb[(t >> 16) & 255] << 16) | (sb[(t >> 8) & 255] << 8) | sb[t & 255]
            t ^= rcon << 24
            rcon = ((rcon << 1) ^ (0x1B if rcon & 0x80 else 0)) & 0xFF
        elif i % 8 == 4:
            t = (sb[t >> 24] << 24) | (sb[(t >> 16) & 255] << 16) | (sb[(t >> 8) & 255] << 8) | sb[t & 255]
        w.append(w[i - 8] ^ t)
    return w


def _enc_block(rk, s0, s1, s2, s3):
    T0, T1, T2, T3, sb = _T0, _T1, _T2, _T3, _SBOX
    s0 ^= rk[0]; s1 ^= rk[1]; s2 ^= rk[2]; s3 ^= rk[3]
    for r in range(1, 14):
        i = 4 * r
        t0 = T0[s0 >> 24] ^ T1[(s1 >> 16) & 255] ^ T2[(s2 >> 8) & 255] ^ T3[s3 & 255] ^ rk[i]
        t1 = T0[s1 >> 24] ^ T1[(s2 >> 16) & 255] ^ T2[(s3 >> 8) & 255] ^ T3[s0 & 255] ^ rk[i + 1]
        t2 = T0[s2 >> 24] ^ T1[(s3 >> 16) & 255] ^ T2[(s0 >> 8) & 255] ^ T3[s1 & 255] ^ rk[i + 2]
        t3 = T0[s3 >> 24] ^ T1[(s0 >> 16) & 255] ^ T2[(s1 >> 8) & 255] ^ T3[s2 & 255] ^ rk[i + 3]
        s0, s1, s2, s3 = t0, t1, t2, t3
    o0 = ((sb[s0 >> 24] << 24) | (sb[(s1 >> 16) & 255] << 16) | (sb[(s2 >> 8) & 255] << 8) | sb[s3 & 255]) ^ rk[56]
    o1 = ((sb[s1 >> 24] << 24) | (sb[(s2 >> 16) & 255] << 16) | (sb[(s3 >> 8) & 255] << 8) | sb[s0 & 255]) ^ rk[57]
    o2 = ((sb[s2 >> 24] << 24) | (sb[(s3 >> 16) & 255] << 16) | (sb[(s0 >> 8) & 255] << 8) | sb[s1 & 255]) ^ rk[58]
    o3 = ((sb[s3 >> 24] << 24) | (sb[(s0 >> 16) & 255] << 16) | (sb[(s1 >> 8) & 255] << 8) | sb[s2 & 255]) ^ rk[59]
    return o0, o1, o2, o3


_GR = 0xE1 << 120


def _gf_mult(x: int, y: int) -> int:
    z, v = 0, y
    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v
        v = (v >> 1) ^ (_GR if v & 1 else 0)
    return z


def _ghash_tables(h: int):
    base = [_gf_mult(1 << b, h) for b in range(128)]
    tabs = []
    for p in range(16):
        t = [0] * 256
        for v in range(1, 256):
            low = (v & -v).bit_length() - 1
            t[v] = t[v & (v - 1)] ^ base[8 * (15 - p) + low]
        tabs.append(t)
    return tabs


def _ghash(tabs, data: bytes, y: int = 0) -> int:
    t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12, t13, t14, t15 = tabs
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        if len(blk) < 16:
            blk = blk + b'\x00' * (16 - len(blk))
        b = (y ^ int.from_bytes(blk, 'big')).to_bytes(16, 'big')
        y = (t0[b[0]] ^ t1[b[1]] ^ t2[b[2]] ^ t3[b[3]] ^ t4[b[4]] ^ t5[b[5]] ^ t6[b[6]] ^ t7[b[7]] ^
             t8[b[8]] ^ t9[b[9]] ^ t10[b[10]] ^ t11[b[11]] ^ t12[b[12]] ^ t13[b[13]] ^ t14[b[14]] ^ t15[b[15]])
    return y


def aes_gcm_encrypt_py(key: bytes, nonce: bytes, data: bytes, aad: bytes = b'') -> bytes:
    """Return ciphertext || 16-byte tag (same layout as cryptography's AESGCM.encrypt)."""
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError('need a 32-byte key and a 12-byte nonce')
    rk = _expand_key(key)
    h = int.from_bytes(struct.pack('>4I', *_enc_block(rk, 0, 0, 0, 0)), 'big')
    tabs = _ghash_tables(h)
    n0, n1, n2 = struct.unpack('>3I', nonce)
    out = bytearray()
    ctr = 2
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        ks = struct.pack('>4I', *_enc_block(rk, n0, n1, n2, ctr))
        ctr = (ctr + 1) & 0xFFFFFFFF
        if len(blk) == 16:
            out += (int.from_bytes(blk, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(16, 'big')
        else:
            out += bytes(a ^ b for a, b in zip(blk, ks))
    y = _ghash(tabs, aad)
    y = _ghash(tabs, bytes(out), y)
    y = _ghash(tabs, struct.pack('>QQ', len(aad) * 8, len(data) * 8), y)
    ek0 = int.from_bytes(struct.pack('>4I', *_enc_block(rk, n0, n1, n2, 1)), 'big')
    return bytes(out) + (y ^ ek0).to_bytes(16, 'big')


# ------------------------------------------------------------------ AES-256-GCM through Android's javax.crypto
_JAVA_OK = None


def _pb(x) -> bytes:
    if x is None:
        return b''
    if isinstance(x, (bytes, bytearray)):
        return bytes(x)
    return bytes((v & 0xFF) for v in x)


def aes_gcm_encrypt_java(key: bytes, nonce: bytes, data: bytes, aad: bytes = b'') -> bytes:
    from jnius import autoclass
    Cipher = autoclass('javax.crypto.Cipher')
    SecretKeySpec = autoclass('javax.crypto.spec.SecretKeySpec')
    GCMParameterSpec = autoclass('javax.crypto.spec.GCMParameterSpec')
    c = Cipher.getInstance('AES/GCM/NoPadding')
    c.init(Cipher.ENCRYPT_MODE, SecretKeySpec(bytes(key), 'AES'), GCMParameterSpec(128, bytes(nonce)))
    if aad:
        c.updateAAD(bytes(aad))
    out = bytearray()
    step = 1 << 20
    for i in range(0, len(data), step):
        out += _pb(c.update(bytes(data[i:i + step])))
    out += _pb(c.doFinal())
    return bytes(out)


def _java_usable() -> bool:
    """True only if Java AES-GCM exists AND gives exactly the same bytes as the built-in implementation."""
    global _JAVA_OK
    if _JAVA_OK is None:
        try:
            k, n, d, a = bytes(range(32)), bytes(range(12)), bytes(range(100)), b'check'
            _JAVA_OK = aes_gcm_encrypt_java(k, n, d, a) == aes_gcm_encrypt_py(k, n, d, a)
        except Exception:
            _JAVA_OK = False
    return _JAVA_OK


def aes_gcm_encrypt(key: bytes, nonce: bytes, data: bytes, aad: bytes = b'') -> bytes:
    if not os.environ.get('SBAHMNI_NO_JAVA_CRYPTO') and _try_import_jnius() and _java_usable():
        return aes_gcm_encrypt_java(key, nonce, data, aad)
    if len(data) > 8 * 2**20:
        print(f'  (using the built-in AES for {len(data) / 2**20:.0f} MB: this is slow, please wait ...)', flush=True)
    return aes_gcm_encrypt_py(key, nonce, data, aad)


def _try_import_jnius() -> bool:
    try:
        import jnius  # noqa: F401
        return True
    except Exception:
        return False
