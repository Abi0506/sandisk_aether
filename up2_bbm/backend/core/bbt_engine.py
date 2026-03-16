"""Compatibility adapter for legacy BBT engine imports."""
from __future__ import annotations

from core.baseline_bbt import BaselineBBT
from core.nand_block import NANDBlock
from core.up2_bbm import UP2BBM


class BBTEngine:
    """Unified facade over UP2BBM and baseline BBT implementations."""

    def __init__(self, total_blocks: int, fpr: float = 0.01):
        self.up2 = UP2BBM(total_blocks=total_blocks, fpr=fpr)
        self.baseline = BaselineBBT(total_blocks=total_blocks)

    def is_bad(self, pba: int, use_baseline: bool = False):
        if use_baseline:
            return self.baseline.is_bad(pba)
        return self.up2.is_bad(pba)

    def mark_bad(
        self,
        pba: int,
        reason: str = "RUNTIME_BAD",
        is_predictive: bool = False,
        wl_index: int | None = None,
        factory: bool = False,
    ) -> None:
        self.up2.mark_bad(
            pba=pba,
            reason=reason,
            is_predictive=is_predictive,
            wl_index=wl_index,
        )
        self.baseline.mark_bad(pba, factory=factory)

    def update_health(self, block: NANDBlock) -> int:
        return self.up2.update_health(block)

    def get_stats(self) -> dict:
        return {
            "up2": self.up2.get_stats(),
            "baseline": {
                "memory_kb": round(self.baseline.memory_bytes / 1024, 4),
                "erase_count": self.baseline.erase_count,
                "query_count": self.baseline.query_count,
            },
        }

