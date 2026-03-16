"""Trend Estimator — linear regression slope over sliding window of F_fused values."""
from __future__ import annotations
from collections import deque


class TrendEstimator:
    """Linear regression slope estimator over a sliding window.

    Positive slope = degrading, negative slope = recovering.
    Uses integer-compatible least-squares formula:
        slope = (N*sum(xy) - sum(x)*sum(y)) / (N*sum(x²) - sum(x)²)
    """

    def __init__(self, window: int = 20):
        self._window = window
        self._history: dict[int, deque] = {}

    def update(self, block_id: int, f_fused: float) -> None:
        """Add a new F_fused observation for a block.

        Args:
            block_id: Physical Block Address
            f_fused: Current fused health score
        """
        if block_id not in self._history:
            self._history[block_id] = deque(maxlen=self._window)
        self._history[block_id].append(f_fused)

    def get_slope(self, block_id: int) -> float:
        """Compute linear regression slope over the window.

        Returns:
            Slope value. Positive = degrading, negative = recovering.
            Returns 0.0 if fewer than 3 samples available.
        """
        if block_id not in self._history:
            return 0.0

        values = list(self._history[block_id])
        n = len(values)
        if n < 3:
            return 0.0

        # Least-squares using integer-compatible formula
        # x = 0, 1, 2, ..., n-1
        sum_x = n * (n - 1) // 2
        sum_x2 = n * (n - 1) * (2 * n - 1) // 6
        sum_y = sum(values)
        sum_xy = sum(i * v for i, v in enumerate(values))

        denominator = n * sum_x2 - sum_x * sum_x
        if denominator == 0:
            return 0.0

        slope = (n * sum_xy - sum_x * sum_y) / denominator
        return slope
