# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Password, session-token, and API-key primitives (stdlib only).

Passwords: PBKDF2-HMAC-SHA256 with per-user salt; the stored string records
algorithm, iterations, salt, and digest so parameters can be raised later.
Session tokens and API keys are random secrets shown once and stored only as
SHA-256 hashes.
"""
import hashlib
import hmac
import secrets

API_KEY_PREFIX = "tya_"


def hash_password(password, iterations):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256$%d$%s$%s" % (iterations, salt.hex(), digest.hex())


def verify_password(password, stored):
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


def new_session_token():
    return secrets.token_urlsafe(32)


def new_api_key():
    return API_KEY_PREFIX + secrets.token_urlsafe(32)


def hash_secret(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def api_key_display_prefix(key):
    return key[:12]
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
