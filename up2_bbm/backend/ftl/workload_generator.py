"""Synthetic I/O trace generator — Zipf-distributed workloads."""
from __future__ import annotations
import numpy as np


class WorkloadGenerator:
    @staticmethod
    def generate_zipf_weights(total_blocks: int, alpha: float = 1.2) -> np.ndarray:
        """Zipf distribution: 20% of blocks receive 80% of traffic."""
        ranks = np.arange(1, total_blocks + 1, dtype=np.float64)
        weights = 1.0 / (ranks ** alpha)
        return weights / weights.sum()
