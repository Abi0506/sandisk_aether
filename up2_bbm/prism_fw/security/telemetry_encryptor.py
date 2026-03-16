"""AES-256-GCM encryption for secure diagnostics telemetry."""
from __future__ import annotations

import os

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except Exception:  # pragma: no cover - runtime environment dependent
    AESGCM = None


class TelemetryEncryptor:
    def __init__(self, key: bytes | None = None):
        self._key = key or os.urandom(32)
        if len(self._key) != 32:
            raise ValueError("AES-256-GCM requires a 32-byte key")

    @property
    def key(self) -> bytes:
        return self._key

    def encrypt(self, plaintext: bytes, aad: bytes | None = None) -> bytes:
        if AESGCM is None:
            raise RuntimeError("cryptography AESGCM backend unavailable")
        nonce = os.urandom(12)
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext, aad)
        return nonce + ciphertext

    def decrypt(self, payload: bytes, aad: bytes | None = None) -> bytes:
        if AESGCM is None:
            raise RuntimeError("cryptography AESGCM backend unavailable")
        if len(payload) < 29:
            raise ValueError("cipher payload too short")
        nonce, ct = payload[:12], payload[12:]
        return AESGCM(self._key).decrypt(nonce, ct, aad)
