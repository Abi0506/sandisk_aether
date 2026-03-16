"""Temporal Convolutional Network predictor.

Despite the class name (kept for backward API compatibility), this uses
a dilated TCN architecture operating on 32-step signal windows — NOT SVM.
"""
from __future__ import annotations
import os
import sys
import numpy as np

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from prism_fw.epe.tcn_predictor import TCNLitePredictor as _TCN


class LSTMPredictor:
    """TCN-Lite predictor (class name kept for backward compat).

    Uses a dilated 1D causal convolutional network trained on 32-step
    telemetry sequences. Fundamentally different from SVM: learns
    degradation trajectories, not single-snapshot features.
    """

    def __init__(self):
        weights = os.path.join(_project_root, 'prism_fw', 'models', 'tcn_lite.npz')
        self._tcn = _TCN(weights)
        self._prev_signals: dict[int, np.ndarray] = {}

    def predict_block(self, block, physics) -> dict:
        """Predict block failure using TCN temporal model.

        Args:
            block: NANDBlock instance
            physics: NANDPhysicsModel instance

        Returns:
            Dict with failure_prob, will_fail, optimal_vref_shift, model
        """
        pba = block.pba
        features = physics.get_block_features(block)

        # Map 6-element feature vector to 11-element signal vector
        # features: [latency, ecc_per_read, vref_shift, pe_ratio, read_ratio, prog_dev]
        wear = features[3]        # pe_ratio
        ecc = features[1]         # ecc_per_read norm
        latency = features[0]     # latency norm
        vref = features[2]        # vref_shift norm
        read_disturb = features[4]
        prog_dev = features[5]

        sig = np.array([
            wear,           # S1_ECR
            ecc,            # S2_ECD
            prog_dev,       # S3_RDA
            latency,        # S4_PLD
            vref,           # S5_VSI
            0.0,            # S6_TSS (thermal — not available from physics)
            wear * 0.5,     # S7_WLG (wear leveling proxy)
            0.0,            # S8_CMR (power noise — not available)
            read_disturb,   # S9_RGV
            0.0,            # S10_LID (LDPC iter depth — filled by PRISM)
            max(wear, ecc), # F_fused proxy
        ], dtype=np.float32)

        prob = self._tcn.push(pba, sig)
        if prob is None:
            prob = float(wear)  # fallback before window fills

        vref_raw = -15 * (block.pe_count / max(block.pe_max, 1)) ** 1.5
        return {
            'failure_prob': float(np.clip(prob, 0, 1)),
            'will_fail': prob > 0.5,
            'optimal_vref_shift': float(vref_raw * 0.5),
            'model': 'TCN-Lite' if self._tcn._loaded else 'fallback',
        }

    def batch_predict_all(self, blocks, physics) -> list[dict]:
        """Batch predict all blocks."""
        return [self.predict_block(b, physics) for b in blocks]

    def get_optimal_vref(self, pba: int) -> float:
        return 0.0
