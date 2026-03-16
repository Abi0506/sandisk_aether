"""Weibull Tracker — online beta estimation via incremental gradient steps."""
from __future__ import annotations
import math
from collections import deque


class WeibullTracker:
    """Online Weibull shape parameter (beta) estimator using incremental
    gradient descent on log-likelihood.

    Classifies wear phase based on beta value:
        beta < 1.0  → INFANT  (decreasing hazard)
        1.0 ≤ beta < 2.0  → STABLE  (constant-ish hazard)
        beta ≥ 2.0  → WEAR_OUT  (increasing hazard)
    """

    GRADIENT_STEP_RATE = 0.02
    WINDOW_SIZE = 200
    BETA_MIN = 0.3
    BETA_MAX = 5.0

    def __init__(self):
        self._beta: dict[int, float] = {}
        self._eta: dict[int, float] = {}
        self._history: dict[int, deque] = {}

    def update(self, block_id: int, f_fused: float, erase_count: int) -> None:
        """Update beta estimate for a block.

        Uses gradient approximation of Weibull log-likelihood derivative
        over the last W f_fused samples.

        Args:
            block_id: Physical Block Address
            f_fused: Current fused health score in [0, 1]
            erase_count: Current erase cycle count
        """
        if block_id not in self._beta:
            self._beta[block_id] = 1.0
            self._eta[block_id] = 1.0
            self._history[block_id] = deque(maxlen=self.WINDOW_SIZE)

        self._history[block_id].append(f_fused)
        samples = list(self._history[block_id])
        n = len(samples)

        if n < 10:
            return

        beta = self._beta[block_id]

        # Approximate gradient of Weibull log-likelihood w.r.t. beta
        # For Weibull(beta, eta), dL/dbeta = N/beta + sum(ln(x)) - (1/eta^beta) * sum(x^beta * ln(x))
        # We use a simplified gradient on the f_fused values
        eps = 1e-10
        pos_samples = [max(s, eps) for s in samples]
        sum_ln = sum(math.log(s) for s in pos_samples)
        sum_xb_lnx = sum(s ** beta * math.log(s) for s in pos_samples)

        # Estimate eta from current samples
        mean_xb = sum(s ** beta for s in pos_samples) / n
        eta_est = mean_xb ** (1.0 / beta) if mean_xb > eps else 1.0
        self._eta[block_id] = max(eps, eta_est)

        eta_b = eta_est ** beta if eta_est > eps else 1.0

        grad = n / max(beta, eps) + sum_ln - sum_xb_lnx / max(eta_b, eps)

        # Gradient step
        beta_new = beta + self.GRADIENT_STEP_RATE * grad / n  # normalize by sample count
        beta_new = max(self.BETA_MIN, min(self.BETA_MAX, beta_new))
        self._beta[block_id] = beta_new

    def get_beta(self, block_id: int) -> float:
        """Get current beta estimate for a block."""
        return self._beta.get(block_id, 1.0)

    def get_phase(self, block_id: int) -> str:
        """Get current wear phase classification.

        Returns:
            'INFANT', 'STABLE', or 'WEAR_OUT'
        """
        beta = self.get_beta(block_id)
        if beta < 1.0:
            return 'INFANT'
        elif beta < 2.0:
            return 'STABLE'
        else:
            return 'WEAR_OUT'

    def get_eta_est(self, block_id: int) -> float:
        """Get estimated scale parameter eta."""
        return self._eta.get(block_id, 1.0)

    def needs_increased_monitoring(self, block_id: int) -> bool:
        """Returns True if beta > 2.5, indicating accelerated wear-out."""
        return self.get_beta(block_id) > 2.5
