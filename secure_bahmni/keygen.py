#!/usr/bin/env python3
"""Generate admin-only RSA keys. Keep private_key.pem offline and backed up securely."""
import getpass, os, sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

out = Path(__file__).resolve().parent / 'keys'; out.mkdir(parents=True, exist_ok=True)
if (out / 'private_key.pem').exists() and '--force' not in sys.argv:
    raise SystemExit('keys/private_key.pem already exists. Overwriting it would make every submission already received '
                     'IMPOSSIBLE to decrypt. Move it away first, or pass --force if you are sure.')
pw = getpass.getpass('Create a strong private-key passphrase: ').encode()
if len(pw) < 12: raise SystemExit('Use at least 12 characters.')
if getpass.getpass('Repeat the passphrase: ').encode() != pw: raise SystemExit('Passphrases do not match; nothing was written.')
key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
priv = out / 'private_key.pem'
fd = os.open(priv, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'wb') as f:
    f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(pw)))
(out / 'public_key.pem').write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
print('Created keys/public_key.pem and keys/private_key.pem. Copy ONLY public_key.pem to student devices. Keep private_key.pem offline.')
