from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet

from directolog.config import get_settings


class CredentialCipher:
    def __init__(self, secret: str | None = None) -> None:
        secret = secret or get_settings().app_secret_key
        digest = hashlib.sha256(secret.encode("utf-8")).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest))

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode("utf-8")).decode("utf-8")

    def decrypt(self, value: str) -> str:
        return self._fernet.decrypt(value.encode("utf-8")).decode("utf-8")


def mask_token(token: str) -> str:
    if len(token) <= 10:
        return "***"
    return f"{token[:4]}...{token[-4:]}"
