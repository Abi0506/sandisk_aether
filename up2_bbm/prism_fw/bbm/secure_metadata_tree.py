"""Secure Metadata Tree (SMT) — Tier 6 Merkle tree over all BBT entries.

Detects any silent corruption of bad-block metadata — hardware defect,
cosmic ray, or tamper. Computed on every BBT write, verified on boot.
"""
from __future__ import annotations
import hashlib
import hmac as _hmac

# In real firmware this comes from a hardware OTP fuse.
FIRMWARE_SECRET = b'up2_bbm_prism_fw_v2_2026'


def sign_entry(block_id: int, reason: str, pe: int) -> bytes:
    """HMAC-SHA256 truncated to 8 bytes per BBT entry."""
    payload = f'{block_id}:{reason}:{pe}'.encode()
    return _hmac.new(FIRMWARE_SECRET, payload, hashlib.sha256).digest()[:8]


def verify_entry(block_id: int, reason: str, pe: int,
                 stored_mac: bytes) -> bool:
    """Verify HMAC signature of a BBT entry."""
    expected = sign_entry(block_id, reason, pe)
    return _hmac.compare_digest(expected, stored_mac)


class SecureMetadataTree:
    """Merkle tree over all cuckoo metadata entries.

    On every mark_bad(): update leaf, recompute root.
    On boot: recompute root, compare against NAND-stored root.
    """

    def __init__(self):
        self._leaves: dict[int, bytes] = {}  # block_id -> SHA256 leaf
        self._root: bytes = hashlib.sha256(b'empty_bbt').digest()
        self._verified = False

    def update_leaf(self, block_id: int, reason: str, pe: int, ts: float):
        """Update leaf hash and recompute Merkle root."""
        payload = f'{block_id}:{reason}:{pe}:{ts:.2f}'.encode()
        self._leaves[block_id] = hashlib.sha256(payload).digest()
        self._root = self._compute_root()

    def _compute_root(self) -> bytes:
        """Recompute Merkle root from all leaf hashes."""
        if not self._leaves:
            return hashlib.sha256(b'empty_bbt').digest()
        layer = list(self._leaves.values())
        while len(layer) > 1:
            if len(layer) % 2:
                layer.append(layer[-1])  # duplicate last for odd count
            layer = [
                hashlib.sha256(layer[i] + layer[i + 1]).digest()
                for i in range(0, len(layer), 2)
            ]
        return layer[0]

    def verify_root(self, stored_root: bytes) -> bool:
        """Verify current root matches stored root from NAND."""
        result = _hmac.compare_digest(self._root, stored_root)
        self._verified = result
        if not result:
            print('[SMT] WARNING: BBT root mismatch — metadata may be corrupt!')
        return result

    @property
    def root_hex(self) -> str:
        return self._root.hex()[:24] + '...'

    def get_stats(self) -> dict:
        return {
            'merkle_root': self.root_hex,
            'leaf_count': len(self._leaves),
            'verified': self._verified,
            'algorithm': 'SHA-256 Merkle tree',
        }
