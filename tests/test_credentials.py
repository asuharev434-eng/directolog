from __future__ import annotations

from directolog.services.credentials import CredentialCipher, mask_token


def test_cipher_roundtrip_without_plaintext_leak() -> None:
    cipher = CredentialCipher("test-secret")
    encrypted = cipher.encrypt("secret-token-value")

    assert encrypted != "secret-token-value"
    assert cipher.decrypt(encrypted) == "secret-token-value"


def test_mask_token() -> None:
    assert mask_token("abcdefghijklmnopqrstuvwxyz") == "abcd...wxyz"
    assert mask_token("short") == "***"
