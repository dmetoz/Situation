"""Authentification minimale pour l'auto-hébergement : mot de passe haché (scrypt) en variable d'env."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import sys


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return base64.b64encode(salt + h).decode()


def verify(pw: str, stored: str) -> bool:
    raw = base64.b64decode(stored)
    salt, h = raw[:16], raw[16:]
    return hmac.compare_digest(h, hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1))


if __name__ == "__main__":  # python -m situation.auth 'motdepasse'
    print(hash_password(sys.argv[1]))
