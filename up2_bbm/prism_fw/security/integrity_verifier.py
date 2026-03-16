"""Diagnostic integrity verification using SHA-256."""
from __future__ import annotations

import hashlib
import json


class IntegrityVerifier:
    def digest(self, payload: dict) -> str:
        canonical_payload = {
            k: v for k, v in dict(payload or {}).items() if k not in ("sha256", "digest")
        }
        canonical = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def verify(self, payload: dict, expected_digest: str) -> bool:
        return self.digest(payload) == str(expected_digest)
