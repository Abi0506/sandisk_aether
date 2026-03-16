"""Exponentially Weighted Average Smoother — per-block per-signal smoothing."""
from __future__ import annotations


class EWASmoother:
    """Exponentially Weighted Average smoother for each signal dimension.

    Maintains per-block, per-signal smoothed state. Supports integer-arithmetic
    mode for firmware compatibility.
    """

    def __init__(self, lambda_vec: list[float]):
        """
        Args:
            lambda_vec: Per-signal smoothing factors in [0, 1].
                        Higher = more weight to new observation.
        """
        self._lambda = lambda_vec
        self._n_signals = len(lambda_vec)
        self._state: dict[int, list[float]] = {}

    def update(self, block_id: int, raw_vector: list[float]) -> list[float]:
        """Update smoothed state for a block and return smoothed vector.

        Args:
            block_id: Physical Block Address
            raw_vector: New observation vector (same length as lambda_vec)

        Returns:
            Smoothed vector of the same length
        """
        if block_id not in self._state:
            self._state[block_id] = list(raw_vector)
        else:
            prev = self._state[block_id]
            for i in range(self._n_signals):
                lam = self._lambda[i]
                prev[i] = lam * raw_vector[i] + (1.0 - lam) * prev[i]
        return list(self._state[block_id])

    def update_int(self, block_id: int, raw_vector_fp: list[int]) -> list[int]:
        """Integer-arithmetic mode: lambda*1000, integer division.

        Args:
            block_id: Physical Block Address
            raw_vector_fp: Fixed-point observation vector (scaled 0-1000)

        Returns:
            Fixed-point smoothed vector (scaled 0-1000)
        """
        lambda_int = [int(l * 1000) for l in self._lambda]
        key = f"int_{block_id}"
        if key not in self._state:
            self._state[key] = [float(v) for v in raw_vector_fp]
        else:
            prev = self._state[key]
            for i in range(self._n_signals):
                li = lambda_int[i]
                prev[i] = (li * raw_vector_fp[i] + (1000 - li) * int(prev[i])) // 1000
        return [int(v) for v in self._state[key]]

    def get(self, block_id: int) -> list[float]:
        """Get current smoothed state for a block.

        Returns:
            Smoothed vector, or zeros if block has no state.
        """
        return list(self._state.get(block_id, [0.0] * self._n_signals))

    def reset(self, block_id: int) -> None:
        """Reset smoothed state for a block."""
        self._state.pop(block_id, None)
        self._state.pop(f"int_{block_id}", None)
