from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_canonical_ml_serving_contract():
    from prism_fw.ml.serving import predict

    signals = {
        'PE_cycles': 0.6,
        'health_score': 0.5,
        'vref_shift': 0.1,
        'error_count': 0.2,
        'wear_ratio': 0.5,
        'latency_ns': 0.3,
        'ecc_rate': 0.4,
        'rber': 0.2,
        'program_time': 0.6,
        'p99_latency': 0.3,
    }
    out = predict(signals, model_version='latest')

    assert set(out.keys()) == {'risk', 'model_version', 'confidence', 'top_features'}
    assert 0.0 <= out['risk'] <= 1.0
    assert 0.0 <= out['confidence'] <= 1.0
    assert isinstance(out['model_version'], str)
    assert isinstance(out['top_features'], list)
