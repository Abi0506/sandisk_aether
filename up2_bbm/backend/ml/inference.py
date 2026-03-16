"""Quantized TinyML inference engine — runtime prediction for blocks.

Supports calibrated RF + Gradient Boosting ensemble for improved
probability estimates, with fallback to legacy SVM model.
"""
from __future__ import annotations
import os
import numpy as np
import joblib

try:
    from prism_fw.ml import predict as serving_predict
except Exception:
    import sys
    _backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _project_root = os.path.dirname(_backend_dir)
    if _project_root not in sys.path:
        sys.path.insert(0, _project_root)
    from prism_fw.ml import predict as serving_predict

try:
    import shap
    _SHAP_AVAILABLE = True
except ImportError:
    _SHAP_AVAILABLE = False
    print('[SHAP] shap not installed, run: pip install shap')

from core.nand_block import NANDBlock
from core.nand_physics import NANDPhysicsModel

SIGNAL_NAMES = [
    'PE_cycles', 'health_score', 'vref_shift', 'error_count',
    'wear_ratio', 'latency_ns', 'ecc_rate', 'rber', 'program_time',
    'p99_latency', 'erase_time', 'vref_drift', 'temperature',
    'power_noise', 'retention_hours', 'latency_index',
    'ecc_rate_dot', 'rber_dot', 'wear_dot',
]


class TinyMLInferenceEngine:
    def __init__(
        self,
        svm_path: str = './ml/models/svm_failure.pkl',
        vref_path: str = './ml/models/vref_regression.pkl',
        rf_path: str = './prism_fw/models/rf_calibrated.pkl',
        gb_path: str = './prism_fw/models/gb_calibrated.pkl',
    ):
        if os.path.exists(svm_path):
            self.failure_model = joblib.load(svm_path)
        else:
            self.failure_model = None
        if os.path.exists(vref_path):
            self.vref_model = joblib.load(vref_path)
        else:
            self.vref_model = None

        # Load calibrated ensemble models (Prompt 8)
        self._ensemble = False
        self.rf_model = None
        self.gb_model = None
        try:
            if os.path.exists(rf_path):
                self.rf_model = joblib.load(rf_path)
            if os.path.exists(gb_path):
                self.gb_model = joblib.load(gb_path)
            if self.rf_model is not None and self.gb_model is not None:
                self._ensemble = True
                print('[ML] Calibrated RF+GB ensemble loaded')
        except Exception as e:
            print(f'[ML] Ensemble load skipped: {e}')
            self._ensemble = False

        self.prediction_cache: dict[int, dict] = {}
        self.prediction_log: list[dict] = []
        self._shap_explainer = None
        if _SHAP_AVAILABLE:
            try:
                base_rf = self.rf_model.named_steps['clf'] if self.rf_model is not None else None
                if base_rf is not None and hasattr(base_rf, 'calibrated_classifiers_'):
                    base_est = base_rf.calibrated_classifiers_[0].estimator
                else:
                    base_est = base_rf
                if base_est is not None:
                    self._shap_explainer = shap.TreeExplainer(base_est)
                    print('[SHAP] TreeExplainer ready')
            except Exception as e:
                print(f'[SHAP] Explainer init failed: {e}')

    def predict_block(self, block: NANDBlock, physics: NANDPhysicsModel) -> dict:
        features = physics.get_block_features(block)
        X = np.array([features])
        block_signals = {
            SIGNAL_NAMES[i]: float(features[i])
            for i in range(min(len(SIGNAL_NAMES), len(features)))
        }
        serving = serving_predict(block_signals, model_version='latest')
        failure_prob = float(serving['risk'])
        will_fail = failure_prob > 0.5
        model_name = f"serving:{serving['model_version']}"

        if self.vref_model is not None:
            vref_shift = float(self.vref_model.predict(X)[0])
        else:
            vref_shift = -15 * (block.pe_count / block.pe_max) ** 1.5

        shap_reasons = []
        if self._shap_explainer is not None:
            try:
                sv = self._shap_explainer.shap_values(X)
                if isinstance(sv, list):
                    sv = sv[1]
                vals = [
                    (SIGNAL_NAMES[i], round(float(sv[0][i]), 4))
                    for i in range(min(len(SIGNAL_NAMES), sv.shape[1]))
                ]
                top3 = sorted(vals, key=lambda x: abs(x[1]), reverse=True)[:3]
                shap_reasons = [
                    {
                        'signal': name,
                        'contribution': val,
                        'direction': 'increasing_risk' if val > 0 else 'decreasing_risk',
                    }
                    for name, val in top3
                ]
            except Exception:
                pass

        result = {
            'pba': block.pba,
            'failure_probability': round(failure_prob, 4),
            'will_fail': will_fail,
            'optimal_vref_shift': round(vref_shift, 3),
            'features': [round(f, 4) for f in features],
            'health_score': block.health_score,
            'model': model_name,
            'model_version': serving['model_version'],
            'confidence': round(float(serving['confidence']), 4),
            'top_features': serving['top_features'],
            'shap_top3': shap_reasons,
            'explanation': (
                f'{shap_reasons[0]["signal"]} is the primary risk driver'
                if shap_reasons else 'explanation unavailable'
            ),
        }
        self.prediction_cache[block.pba] = result
        if will_fail:
            self.prediction_log.append({**result, 'step': len(self.prediction_log)})
        return result

    def get_optimal_vref(self, pba: int) -> float:
        if pba in self.prediction_cache:
            return self.prediction_cache[pba]['optimal_vref_shift']
        return 0.0

    def simulate_ldpc_with_ml(self, pba: int, block: NANDBlock) -> dict:
        # Baseline: iterative soft-read (10 voltage steps)
        baseline_latency_ms = 3.0 + np.random.exponential(1.0)

        # ML-guided: single targeted shift
        vref = self.get_optimal_vref(pba)
        ml_latency_ms = 0.1 + abs(np.random.normal(0, 0.05))

        ml_success = block.ecc_errors_recent < 80
        baseline_success = ml_success or block.ecc_errors_recent < 95

        return {
            'pba': pba,
            'baseline_latency_ms': round(baseline_latency_ms, 3),
            'ml_latency_ms': round(ml_latency_ms, 4),
            'ml_speedup': round(baseline_latency_ms / max(ml_latency_ms, 0.001), 1),
            'ml_success': ml_success,
            'baseline_success': baseline_success,
            'applied_vref': round(vref, 3),
        }

    def batch_predict_all(
        self, blocks: list[NANDBlock], physics: NANDPhysicsModel
    ) -> list[dict]:
        return [self.predict_block(b, physics) for b in blocks if not b.is_bad]

