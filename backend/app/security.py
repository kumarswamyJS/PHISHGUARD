from __future__ import annotations

import hashlib
import hmac
import secrets
import time

N, R, P = 1 << 15, 8, 1
SCRYPT_MAX_MEMORY = 64 * 1024 * 1024


def now() -> int:
    return int(time.time())


def secret() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    result = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, maxmem=SCRYPT_MAX_MEMORY, dklen=32)
    return f"scrypt:{salt.hex()}:{result.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt_hex, expected = stored.split(":", 2)
        if algo != "scrypt":
            return False
        result = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=N, r=R, p=P, maxmem=SCRYPT_MAX_MEMORY, dklen=32)
        return hmac.compare_digest(result.hex(), expected)
    except (ValueError, TypeError):
        return False
