"""Ensemble Fusion — adaptive weight fusion of QDF, IFAD, Weibull, and TCN-Lite."""
from __future__ import annotations
import math


class EnsembleFusion:
    """Adaptive ensemble fusion of four prediction components.

    Phase-specific weights + optional TCN predictor.
    TCN weight is redistributed proportionally when P_TCN is None.
    """

    PHASE_WEIGHTS = {
        'INFANT':    {'QDF': 0.40, 'IFAD': 0.25, 'WSP': 0.10, 'TCN': 0.25},
        'STABLE':    {'QDF': 0.35, 'IFAD': 0.20, 'WSP': 0.20, 'TCN': 0.25},
        'WEAR_OUT':  {'QDF': 0.25, 'IFAD': 0.15, 'WSP': 0.35, 'TCN': 0.25},
        'HIGH_ANOM': {'QDF': 0.30, 'IFAD': 0.35, 'WSP': 0.15, 'TCN': 0.20},
    }

    def fuse(
        self,
        P_QDF: float,
        P_IFAD: float,
        P_WSP: float,
        P_TCN: float | None = None,
        phase: str = 'STABLE',
        anomaly_score: float = 0.0,
        pattern_library=None,
        feature_vector=None,
        pattern_label: str = 'UNLABELED',
    ) -> tuple[float, float, float]:
        """Fuse predictor outputs into a single risk score R with confidence interval.

        Args:
            P_QDF: QDF failure probability [0, 1]
            P_IFAD: IFAD anomaly score [0, 1]
            P_WSP: Weibull survival failure probability [0, 1]
            P_TCN: TCN-Lite prediction [0, 1] or None if window not full
            phase: Wear phase ('INFANT', 'STABLE', 'WEAR_OUT')
            anomaly_score: Raw anomaly score from IFAD
            pattern_library: Optional FailurePatternLibrary instance
            feature_vector: Optional normalized feature vector for pattern checks
            pattern_label: Label used when adding novel patterns

        Returns:
            (R, R_lo, R_hi) — risk score with Taylor-approx confidence interval
        """
        # Select weight profile
        if anomaly_score > 0.7:
            w = dict(self.PHASE_WEIGHTS['HIGH_ANOM'])
        else:
            w = dict(self.PHASE_WEIGHTS.get(phase, self.PHASE_WEIGHTS['STABLE']))

        if P_TCN is None:
            # Redistribute TCN weight proportionally to QDF, IFAD, WSP
            w_total = w['QDF'] + w['IFAD'] + w['WSP']
            if w_total > 0:
                scale = 1.0 / w_total
                R = (w['QDF'] * scale * P_QDF +
                     w['IFAD'] * scale * P_IFAD +
                     w['WSP'] * scale * P_WSP)
            else:
                R = (P_QDF + P_IFAD + P_WSP) / 3.0

            # Taylor CI (3 predictors)
            var = ((w['QDF'] * scale) ** 2 * P_QDF * (1 - P_QDF) +
                   (w['IFAD'] * scale) ** 2 * P_IFAD * (1 - P_IFAD) +
                   (w['WSP'] * scale) ** 2 * P_WSP * (1 - P_WSP))
        else:
            R = (w['QDF'] * P_QDF + w['IFAD'] * P_IFAD +
                 w['WSP'] * P_WSP + w['TCN'] * P_TCN)

            # Taylor CI (4 predictors)
            var = (w['QDF'] ** 2 * P_QDF * (1 - P_QDF) +
                   w['IFAD'] ** 2 * P_IFAD * (1 - P_IFAD) +
                   w['WSP'] ** 2 * P_WSP * (1 - P_WSP) +
                   w['TCN'] ** 2 * P_TCN * (1 - P_TCN))

        sigma = math.sqrt(var + 1e-9)
        R = max(0.0, min(1.0, R))
        R_lo = max(0.0, R - 1.96 * sigma)
        R_hi = min(1.0, R + 1.96 * sigma)

        # Optional self-learning pattern library hook for high-anomaly events.
        if pattern_library is not None and feature_vector is not None and anomaly_score > 0.70:
            try:
                similar = pattern_library.find_similar_pattern(feature_vector)
                if similar is None:
                    detected = pattern_library.detect_new_pattern(feature_vector)
                    if detected.get('is_new', False):
                        pattern_library.add_pattern(
                            feature_vector=feature_vector,
                            label=pattern_label,
                            failure_type='ANOMALOUS_DEGRADATION',
                            metadata={
                                'phase': phase,
                                'anomaly_score': round(float(anomaly_score), 4),
                                'risk_score': round(float(R), 4),
                            },
                        )
            except Exception:
                pass

        return float(R), float(R_lo), float(R_hi)

    def get_signal_contributions(self, block_state: dict) -> dict[str, float]:
        """Compute per-signal contributions to the risk score for explainability."""
        signals = block_state.get('norm_signals', {})

        W_CALIB = [0.15, 0.18, 0.12, 0.10, 0.12, 0.08, 0.09, 0.06, 0.05, 0.05]
        SIGNAL_NAMES = [
            'S1_ECR', 'S2_ECD', 'S3_RDA', 'S4_PLD', 'S5_VSI',
            'S6_TSS', 'S7_WLG', 'S8_CMR', 'S9_RGV', 'S10_LID',
        ]

        contributions = {}
        total = 0.0
        for i, name in enumerate(SIGNAL_NAMES):
            val = signals.get(name, 0.0)
            contrib = W_CALIB[i] * val
            contributions[name] = contrib
            total += contrib

        if total > 0:
            for name in contributions:
                contributions[name] = round(contributions[name] / total * 100, 1)

        return contributions
