"""Shamir secret sharing for distributed telemetry key custody."""
from __future__ import annotations

import secrets


class KeySharingManager:
    """Simple Shamir Secret Sharing over a large prime field."""

    # Prime > 2^256 to support 256-bit AES keys.
    PRIME = (1 << 521) - 1

    def split_key(self, key: bytes, n_shares: int = 5, threshold: int = 3) -> list[dict]:
        if not (2 <= threshold <= n_shares):
            raise ValueError("threshold must satisfy 2 <= threshold <= n_shares")
        secret = int.from_bytes(key, "big")
        if secret >= self.PRIME:
            raise ValueError("secret too large for selected field prime")

        coeffs = [secret] + [secrets.randbelow(self.PRIME - 1) + 1 for _ in range(threshold - 1)]
        shares = []
        for x in range(1, n_shares + 1):
            y = 0
            x_pow = 1
            for c in coeffs:
                y = (y + c * x_pow) % self.PRIME
                x_pow = (x_pow * x) % self.PRIME
            shares.append({"x": x, "y": hex(y)})
        return shares

    def reconstruct_key(self, shares: list[dict], key_len: int = 32) -> bytes:
        if len(shares) < 2:
            raise ValueError("at least two shares are required")

        points = [(int(s["x"]), int(str(s["y"]), 16)) for s in shares]
        secret = 0

        for i, (x_i, y_i) in enumerate(points):
            num = 1
            den = 1
            for j, (x_j, _y_j) in enumerate(points):
                if i == j:
                    continue
                num = (num * (-x_j)) % self.PRIME
                den = (den * (x_i - x_j)) % self.PRIME
            lagrange = num * pow(den, -1, self.PRIME)
            secret = (secret + y_i * lagrange) % self.PRIME

        return int(secret).to_bytes(key_len, "big")
