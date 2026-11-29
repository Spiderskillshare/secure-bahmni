"""The Android build has no 'cryptography' package: the student side must still produce files the administrator can
decrypt, and verify the signed server address. These tests prove byte-compatibility with the normal package."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import portable_crypto as pc
import secure_crypto, secure_location


def _env():
    e = dict(os.environ); e['SBAHMNI_PORTABLE_CRYPTO'] = '1'; e['PYTHONPATH'] = str(ROOT)
    return e


class PortableCrypto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.priv = rsa.generate_private_key(65537, 2048)
        cls.pem = cls.priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        cls.pub = pc.load_rsa_public(cls.pem)

    def test_aes_gcm_matches_cryptography(self):
        for n in (0, 1, 15, 16, 17, 33, 1000, 5000):
            k, nonce, d, a = os.urandom(32), os.urandom(12), os.urandom(n), os.urandom(21)
            self.assertEqual(pc.aes_gcm_encrypt_py(k, nonce, d, a), AESGCM(k).encrypt(nonce, d, a))

    def test_oaep_decrypts_with_cryptography(self):
        oaep = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
        m = os.urandom(32)
        self.assertEqual(self.priv.decrypt(pc.rsa_oaep_encrypt(self.pub, m), oaep), m)

    def test_pss_verify_and_tamper(self):
        pss = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)
        sig = self.priv.sign(b'hello', pss, hashes.SHA256())
        self.assertTrue(pc.rsa_pss_verify(self.pub, b'hello', sig))
        self.assertFalse(pc.rsa_pss_verify(self.pub, b'hellO', sig))
        self.assertFalse(pc.rsa_pss_verify(self.pub, b'hello', sig[:-1] + bytes([sig[-1] ^ 1])))

    def test_bad_keys_rejected(self):
        for bad in (b'junk', b'-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n'):
            with self.assertRaises(Exception):
                pc.load_rsa_public(bad)

    def test_student_side_without_cryptography_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'pub.pem').write_bytes(self.pem)
            (t / 'priv.pem').write_bytes(self.priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            src = t / 'ward.db'; src.write_bytes(os.urandom(70000))
            code = ("import secure_crypto as s,sys;assert not s.HAVE_CRYPTOGRAPHY;"
                    "s.encrypt_file(sys.argv[1],sys.argv[2],sys.argv[3],'student01')")
            r = subprocess.run([sys.executable, '-c', code, str(src), str(t / 'pub.pem'), str(t / 'out.sbh')],
                               env=_env(), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            info = secure_crypto.decrypt_file(t / 'out.sbh', t / 'priv.pem', None, t / 'back.db')
            self.assertEqual(info['student_id'], 'student01')
            self.assertEqual((t / 'back.db').read_bytes(), src.read_bytes())

    def test_signed_location_verified_without_cryptography(self):
        doc = secure_location.sign_doc(self.priv, 'https://inbox.example.org', 1700000000)
        bad = json.loads(json.dumps(doc)); bad['payload']['server'] = 'https://evil.example.org'
        code = ("import json,sys,secure_location as l;assert not l.HAVE_CRYPTOGRAPHY;pem=open(sys.argv[1],'rb').read();"
                "print(l.verify_doc(json.loads(sys.argv[2]),pem)['server']);"
                "\ntry:\n l.verify_doc(json.loads(sys.argv[3]),pem);print('ACCEPTED-BAD')\nexcept ValueError:\n print('rejected')")
        with tempfile.TemporaryDirectory() as t:
            Path(t, 'pub.pem').write_bytes(self.pem)
            r = subprocess.run([sys.executable, '-c', code, str(Path(t, 'pub.pem')), json.dumps(doc), json.dumps(bad)],
                               env=_env(), capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ['https://inbox.example.org', 'rejected'], r.stderr)


if __name__ == '__main__':
    unittest.main()
