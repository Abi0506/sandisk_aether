"""Word-Line Health Matrix — sub-block failure tracking for 3D NAND.

Tier 4 of UP²-BBM: tracks per-wordline health with continuous decay
model. Enables partial block recovery when only some wordlines fail.
"""
from __future__ import annotations


class WordLineHealthMatrix:
    """Per-wordline health tracking for sub-block recovery."""

    WORDLINES_PER_BLOCK = 64
    PAGES_PER_WORDLINE = 16
    PAGE_SIZE_BYTES = 4096
    DEGRADED_THRESHOLD = 0.95
    FAILED_THRESHOLD = 0.10

    def __init__(self, num_blocks: int = 256, wordlines_per_block: int = 64):
        self.num_blocks = num_blocks
        self.wordlines_per_block = wordlines_per_block
        # Keep dict-based layout for backward compatibility with tests/callers.
        self.health_matrix: dict[int, list[float]] = {}
        # Presence means this block has at least one failed wordline.
        self.wl_index: dict[int, int] = {}

    def _ensure_block(self, pba: int) -> None:
        if pba not in self.health_matrix:
            self.health_matrix[pba] = [1.0] * self.wordlines_per_block

    def mark_wl_bad(self, pba: int, wl_index: int) -> None:
        self._ensure_block(pba)
        idx = wl_index % self.wordlines_per_block
        self.health_matrix[pba][idx] = 0.0
        self.wl_index[pba] = 1

    def decay_wordline(
        self,
        block_id: int | None = None,
        wordline_id: int | None = None,
        decay_factor: float = 0.98,
        pba: int | None = None,
        wl_id: int | None = None,
    ):
        """Decay wordline health; accepts both old and new parameter names."""
        if pba is not None:
            block_id = pba
        if wl_id is not None:
            wordline_id = wl_id
        if block_id is None or wordline_id is None:
            return
        if block_id < 0 or block_id >= self.num_blocks:
            return

        self._ensure_block(block_id)
        idx = wordline_id % self.wordlines_per_block
        self.health_matrix[block_id][idx] *= decay_factor
        self.health_matrix[block_id][idx] = max(0.0, self.health_matrix[block_id][idx])

        if self.health_matrix[block_id][idx] <= self.FAILED_THRESHOLD:
            self.wl_index[block_id] = 1

    def get_recoverable_wordlines(self, block_id: int) -> list[int]:
        """Return recoverable wordline indices for a block."""
        if block_id < 0 or block_id >= self.num_blocks:
            return []
        self._ensure_block(block_id)
        return [
            wl_id for wl_id, health in enumerate(self.health_matrix[block_id])
            if health > self.FAILED_THRESHOLD
        ]

    def get_block_health_summary(self, block_id: int) -> dict:
        if block_id < 0 or block_id >= self.num_blocks:
            return {}
        self._ensure_block(block_id)
        wl = self.health_matrix[block_id]
        return {
            'min_health': min(wl),
            'mean_health': sum(wl) / len(wl),
            'degraded_count': self.get_degraded_count(block_id),
            'failed_count': sum(1 for h in wl if h <= self.FAILED_THRESHOLD),
        }

    def get_degraded_count(self, pba: int) -> int:
        self._ensure_block(pba)
        return sum(1 for h in self.health_matrix[pba] if h < self.DEGRADED_THRESHOLD)

    def get_good_wl_fraction(self, pba: int) -> float:
        if pba not in self.health_matrix:
            return 1.0
        good = sum(1 for h in self.health_matrix[pba] if h > self.FAILED_THRESHOLD)
        return good / float(self.wordlines_per_block)

    def is_fully_bad(self, pba: int) -> bool:
        if pba not in self.health_matrix:
            return False
        return all(h <= self.FAILED_THRESHOLD for h in self.health_matrix[pba])

    @property
    def active_block_count(self) -> int:
        return sum(1 for pba in self.health_matrix if self.get_degraded_count(pba) > 0)

    @property
    def total_degraded_wordlines(self) -> int:
        return sum(self.get_degraded_count(pba) for pba in self.health_matrix)

    @property
    def capacity_recovered_mb(self) -> float:
        total_recoverable_pages = 0
        for pba in self.health_matrix:
            total_recoverable_pages += len(self.get_recoverable_wordlines(pba)) * self.PAGES_PER_WORDLINE
        return (total_recoverable_pages * self.PAGE_SIZE_BYTES) / (1024 * 1024)
