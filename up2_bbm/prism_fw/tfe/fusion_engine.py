"""Fusion Engine — weighted fusion of 10 normalized signals with EWA smoothing."""
from __future__ import annotations
import numpy as np
from collections import deque
from dataclasses import dataclass

# Feature group sizes:
# Raw signals:         15
# Rate of change:      15
# Acceleration:        15
# Rolling mean:        15
# Rolling std:         14
# Signal ratios:        6
# Cross products:       6
# Entropy score:        1
# Weibull proxy:        1
# Cumulative anomaly:   1
# TOTAL:              109

FEATURE_NAMES_109 = (
    [f'S{i+1}_raw' for i in range(15)] +
    [f'S{i+1}_dot' for i in range(15)] +
    [f'S{i+1}_ddot' for i in range(15)] +
    [f'S{i+1}_rmean' for i in range(15)] +
    [f'S{i+1}_rstd' for i in range(14)] +
    ['ratio_ECR_ECD', 'ratio_PLD_RDA', 'ratio_VSI_TSS',
     'ratio_LID_UCSE', 'ratio_CMR_HLAL', 'ratio_TWA_TRA'] +
    ['cross_ECR_ECD', 'cross_PLD_UCSE', 'cross_VSI_WLG',
     'cross_CMR_RDA', 'cross_TSS_LID', 'cross_WLG_UCSE'] +
    [f'S{i+1}_absdot' for i in range(10)] +
    [f'S{i+1}_rrange' for i in range(10)] +
    ['entropy_score', 'weibull_proxy', 'cumulative_anomaly']
)


class PhysicsFeatureEngineer:
    """Extends 15 raw signals to 109 physics-informed features."""
    WINDOW = 20

    def __init__(self):
        self._history: dict[int, deque] = {}
        self._cum_anomaly: dict[int, float] = {}

    def extract(self, block_id: int, signals: np.ndarray) -> np.ndarray:
        """
        Input: 15-element normalized signal array.
        Output: 109-element feature vector.
        """
        s = np.clip(signals[:15].astype(np.float32), 0, 1)
        h = self._history.setdefault(block_id, deque(maxlen=self.WINDOW))
        h.append(s.copy())

        arr = np.array(h, dtype=np.float32)

        raw = s

        dot = (s - arr[-2]) if len(arr) >= 2 else np.zeros(15, np.float32)

        if len(arr) >= 3:
            ddot = (s - arr[-2]) - (arr[-2] - arr[-3])
        else:
            ddot = np.zeros(15, np.float32)

        rmean = arr.mean(axis=0)
        rstd = arr.std(axis=0)[:14]

        eps = 1e-6
        ratios = np.array([
            s[0] / (s[1] + eps),
            s[3] / (s[2] + eps),
            s[4] / (s[5] + eps),
            s[9] / (s[10] + eps),
            s[7] / (s[12] + eps),
            s[13] / (s[14] + eps),
        ], dtype=np.float32).clip(0, 2)

        cross = np.array([
            s[0] * s[1],
            s[3] * s[10],
            s[4] * s[6],
            s[7] * s[2],
            s[5] * s[9],
            s[6] * s[10],
        ], dtype=np.float32)

        abs_dot = np.abs(dot[:10]).astype(np.float32)

        rmin = arr.min(axis=0)[:10]
        rmax = arr.max(axis=0)[:10]
        rolling_range = (rmax - rmin).astype(np.float32)

        sn = np.clip(s, 1e-9, 1.0)
        sn = sn / sn.sum()
        H = -float(np.sum(sn * np.log2(sn + 1e-12)))
        entropy = float(np.clip(abs(H / np.log2(15) - 0.5) * 2, 0, 1))

        if len(arr) >= 5:
            slope = float(np.polyfit(np.arange(len(arr)), arr[:, 0], 1)[0])
            weibull_p = float(np.clip(slope * 50 + 0.5, 0, 1))
        else:
            weibull_p = float(s[0])

        prev_cum = self._cum_anomaly.get(block_id, 0.0)
        instant = float(np.mean(np.abs(dot)))
        cum_anom = float(0.95 * prev_cum + 0.05 * instant)
        self._cum_anomaly[block_id] = cum_anom
        cum_feature = float(np.clip(cum_anom * 20, 0, 1))

        feat = np.concatenate([
            raw, dot, ddot, rmean, rstd,
            ratios, cross,
            abs_dot, rolling_range,
            [entropy, weibull_p, cum_feature],
        ]).astype(np.float32)

        assert len(feat) == 109, f'Expected 109 features, got {len(feat)}'
        return feat

    @staticmethod
    def feature_names() -> list[str]:
        return list(FEATURE_NAMES_109)

    @staticmethod
    def n_features() -> int:
        return 109

class AdaptiveWeightUpdater:
    """
    Online gradient descent updater for TFE signal weights.
    Treats the 10-element alpha vector as learnable parameters.
    Updates when AMPE confirms a prediction outcome.
    Weights are clipped to [CLIP_MIN, CLIP_MAX] and renormalized to sum=1.
    """
    LR       = 0.005
    CLIP_MIN = 0.01
    CLIP_MAX = 0.40
    LOG_EVERY = 100

    def __init__(self, n_signals: int = 10):
        self._alpha = np.array([
            0.15, 0.20, 0.10, 0.15, 0.08,
            0.12, 0.05, 0.03, 0.07, 0.05
        ], dtype=np.float64)[:n_signals]
        # Renormalize in case n_signals != 10
        self._alpha /= self._alpha.sum()
        self._initial   = self._alpha.copy()
        self._n_updates = 0
        self._n_signals = n_signals

    @property
    def weights(self) -> np.ndarray:
        return self._alpha.copy()

    def update(self, signals: np.ndarray,
               predicted_risk: float,
               outcome_confirmed_bad: bool):
        """
        Gradient step toward correct outcome.
        error = true_label - predicted_risk
        gradient = error * signal_value  (for each signal)
        """
        S    = np.clip(np.array(signals[:self._n_signals], dtype=np.float64), 0.0, 1.0)
        err  = float(outcome_confirmed_bad) - float(predicted_risk)
        grad = err * S

        self._alpha += self.LR * grad
        self._alpha  = np.clip(self._alpha, self.CLIP_MIN, self.CLIP_MAX)
        total = self._alpha.sum()
        if total > 0:
            self._alpha /= total

        self._n_updates += 1
        if self._n_updates % self.LOG_EVERY == 0:
            drift     = float(np.abs(self._alpha - self._initial).max())
            top_sig   = int(np.argmax(self._alpha))
            top_weight= float(self._alpha[top_sig])
            print(f'[AdaptiveWeights] {self._n_updates} updates, '
                  f'max_drift={drift:.4f}, '
                  f'top_signal=S{top_sig+1} ({top_weight:.3f})')



class FusionEngine:
    """Weighted fusion of 10 normalized telemetry signals into a single
    fused health vector F_fused, with cross-signal correlation penalty
    and EWA smoothing.
    """

    # Calibrated weight vector (sums to 1.0)
    W_CALIB = [0.15, 0.18, 0.12, 0.10, 0.12, 0.08, 0.09, 0.06, 0.05, 0.05]

    # Cross-signal correlation penalty coefficient
    ALPHA = 0.08

    # Per-signal EWA smoothing lambdas
    LAMBDA = [0.15, 0.35, 0.35, 0.25, 0.25, 0.15, 0.35, 0.25, 0.35, 0.35]

    SIGNAL_ORDER = [
        'S1_ECR', 'S2_ECD', 'S3_RDA', 'S4_PLD', 'S5_VSI',
        'S6_TSS', 'S7_WLG', 'S8_CMR', 'S9_RGV', 'S10_LID',
    ]

    def __init__(self):
        # Per-block smoothed signal vectors
        self._smooth: dict[int, list[float]] = {}
        self.weight_updater = AdaptiveWeightUpdater(n_signals=10)

    def update(self, block_id: int, norm_signals: dict[str, float]) -> float:
        """Update fusion state for a block and return F_fused.

        Args:
            block_id: Physical Block Address
            norm_signals: Dictionary of normalized signal values in [0, 1]

        Returns:
            F_fused scalar health fusion score (higher = more degraded)
        """
        # Extract ordered signal vector
        vec = [norm_signals.get(name, 0.0) for name in self.SIGNAL_ORDER]

        # EWA smoothing
        if block_id not in self._smooth:
            self._smooth[block_id] = list(vec)
        else:
            prev = self._smooth[block_id]
            for i in range(10):
                lam = self.LAMBDA[i]
                prev[i] = lam * vec[i] + (1.0 - lam) * prev[i]

        smoothed = self._smooth[block_id]

        # Weighted fusion using AdaptiveWeights
        current_weights = self.weight_updater.weights
        f_base = sum(w * s for w, s in zip(current_weights, smoothed))

        # Cross-signal correlation penalty
        # ECC+Vref simultaneous: S2*S5
        # Disturb+WL-gradient: S3*S7
        s2 = smoothed[1]  # S2_ECD
        s5 = smoothed[4]  # S5_VSI
        s3 = smoothed[2]  # S3_RDA
        s7 = smoothed[6]  # S7_WLG
        correlation_penalty = self.ALPHA * (s2 * s5 + s3 * s7) / 2.0

        f_fused = min(1.0, max(0.0, f_base + correlation_penalty))

        return f_fused

    def get_vector(self, block_id: int) -> list[float]:
        """Get the current smoothed signal vector for a block.

        Args:
            block_id: Physical Block Address

        Returns:
            10-element list of smoothed signal values
        """
        return list(self._smooth.get(block_id, [0.0] * 10))

    def get_contributions(self, block_id: int) -> dict[str, float]:
        """Get per-signal weighted contribution to F_fused.

        Returns:
            Dictionary mapping signal name to its weighted contribution.
        """
        smoothed = self._smooth.get(block_id, [0.0] * 10)
        contributions = {}
        for i, name in enumerate(self.SIGNAL_ORDER):
            contributions[name] = self.W_CALIB[i] * smoothed[i]
        return contributions
