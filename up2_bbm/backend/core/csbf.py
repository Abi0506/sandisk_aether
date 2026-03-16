"""Cache-Sectorized Bloom Filter — cache-line-aligned probabilistic lookup."""
from __future__ import annotations
import math
import numpy as np


class CacheSectorizedBloomFilter:
    def __init__(self, n_elements: int = 1000, fpr: float = 0.01, sector_bits: int = 512):
        self.sector_bits = sector_bits  # 512 bits = 64 bytes = one cache line
        total_bits_needed = math.ceil(-n_elements * math.log(fpr) / (math.log(2) ** 2))
        self.n_sectors = max(1, math.ceil(total_bits_needed / sector_bits))
        # 8 uint64 values per sector (8 × 64 bits = 512 bits)
        self.sectors = np.zeros(self.n_sectors * 8, dtype=np.uint64)
        self.false_positive_count = 0
        self.query_count = 0

    def _hash(self, pba: int) -> tuple:
        h = pba & 0xFFFFFFFF
        h ^= h >> 16
        h = (h * 0x45D9F3B) & 0xFFFFFFFF
        h ^= h >> 16
        h = (h * 0x45D9F3B) & 0xFFFFFFFF
        h ^= h >> 16
        sector_idx = (h >> 9) % self.n_sectors
        bit_idx = h & 0x1FF  # lower 9 bits → 0-511
        return (sector_idx, bit_idx)

    def insert(self, pba: int) -> None:
        sector_idx, bit_idx = self._hash(pba)
        word_idx = bit_idx // 64
        bit_in_word = bit_idx % 64
        self.sectors[sector_idx * 8 + word_idx] |= np.uint64(1 << bit_in_word)

    def query(self, pba: int) -> bool:
        self.query_count += 1
        sector_idx, bit_idx = self._hash(pba)
        word_idx = bit_idx // 64
        bit_in_word = bit_idx % 64
        word = int(self.sectors[sector_idx * 8 + word_idx])
        return bool(word & (1 << bit_in_word))

    def rebuild_from_set(self, bad_pba_set: set) -> None:
        self.sectors[:] = np.uint64(0)
        for pba in bad_pba_set:
            self.insert(pba)

    @property
    def memory_bytes(self) -> int:
        return self.n_sectors * 64
