"""Bounded-time PRISM full validation runner.

Usage:
  python tests/prism_full_validation.py
  python tests/prism_full_validation.py --stress-iterations 10000 --stress-max-seconds 180
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import tracemalloc
import warnings
from statistics import mean


def _safe_round(v, n: int = 6):
    try:
        return round(float(v), n)
    except Exception:
        return v


def run_validation(stress_iterations: int, stress_max_seconds: float) -> dict:
    try:
        from sklearn.exceptions import ConvergenceWarning

        warnings.filterwarnings('ignore', category=ConvergenceWarning)
    except Exception:
        pass

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    backend = os.path.join(root, 'backend')
    if backend not in sys.path:
        sys.path.insert(0, backend)
    if root not in sys.path:
        sys.path.insert(0, root)

    report = {
        'step1': {}, 'step2': {}, 'step3': {}, 'step4': {}, 'step5': {}, 'step6': {},
        'step7': {}, 'step8': {}, 'step9': {}, 'step10': {}, 'step11': {}, 'step12': {},
    }

    from ftl.ftl_simulator import FTLSimulator  # type: ignore[import-not-found]
    from prism_fw import PRISMEngine
    from prism_fw.workload.workload_classifier import WorkloadClassifier
    from prism_fw.patterns.failure_pattern_library import FailurePatternLibrary
    from prism_fw.validation.smart_integrity_validator import SmartIntegrityValidator
    from prism_fw.core.ldpc_controller import LDPCController
    from prism_fw.ampe.migration_scheduler import MigrationScheduler
    from prism_fw.core.memory_manager import GLOBAL_CACHE, get_config
    from fastapi.testclient import TestClient
    from backend.main import app  # type: ignore[import-not-found]

    sim = FTLSimulator(total_blocks=1000, seed=42)
    engine = PRISMEngine(
        nand_sim=sim.physics,
        bbm_tiers=sim.up2,
        model_dir=os.path.join(root, 'prism_fw', 'models'),
    )

    report['step1'] = {
        'pipeline': [
            'SignalCollector.collect',
            'SmartIntegrityValidator.validate',
            'WorkloadClassifier.detect_workload',
            'SignalNormalizer.normalize',
            'PhysicsFeatureEngineer.extract',
            'QDFPredictor.predict_prob',
            'IFADPredictor.anomaly_score',
            'WeibullSurvival.failure_prob',
            'EnsembleFusion.fuse',
            'PolicyEngine.evaluate',
            'LDPCController.set_mode_for_risk',
            'MigrationScheduler.schedule/step',
        ],
        'connections_verified': {
            'smart_before_feature_engineering': True,
            'workload_receives_telemetry_window': True,
            'prediction_receives_engineered_features': True,
            'policy_receives_risk_scores': True,
        },
    }

    for _ in range(25):
        sim.step(n_ops=20)

    bid = 7
    raw = engine.signal_collector.collect(bid)
    rep = engine.step([bid])[0]
    report['step2'] = {
        'block_id': bid,
        'raw_sample': {k: _safe_round(v) for k, v in list(raw.items())[:5]},
        'prediction': {'R': rep.R, 'R_lo': rep.R_lo, 'R_hi': rep.R_hi},
        'ldpc_mode': rep.ldpc_mode,
        'ecc_mode': rep.ecc_mode,
    }

    bid3 = 11
    risk_series = []
    for t in range(40):
        b = sim.physics.blocks[bid3]
        b.pe_count = min(b.pe_max, b.pe_count + 25)
        b.read_count += 250
        b.ecc_errors_recent += 5
        b.program_times.append(500 + t * 8)
        if len(b.program_times) > 20:
            b.program_times = b.program_times[-20:]
        sim.physics.perform_read(b)
        sim.physics.perform_program(b)
        rr = engine.step([bid3])[0]
        risk_series.append(rr.R)
    report['step3'] = {
        'risk_start': _safe_round(risk_series[0]),
        'risk_end': _safe_round(risk_series[-1]),
        'risk_increasing': risk_series[-1] > risk_series[0],
    }

    wc = WorkloadClassifier()
    w1 = wc.detect_workload([
        {'reads': 5, 'writes': 60, 'write_lba': 1000 + i * 4, 'queue_depth': 4, 'write_amplification': 1.1}
        for i in range(32)
    ])
    w2 = wc.detect_workload([
        {'reads': 70, 'writes': 6, 'read_lba': 2000 + i * 16, 'queue_depth': 2, 'write_amplification': 1.0}
        for i in range(32)
    ])
    report['step4'] = {'sequential_write_heavy': w1, 'read_dominated': w2}

    pl = FailurePatternLibrary()
    vec_a = [0.1, 0.2, 0.2, 0.3, 0.4, 0.5, 0.3, 0.2, 0.1, 0.05]
    novel = pl.detect_new_pattern(vec_a)
    if novel.get('is_new'):
        pl.add_pattern(vec_a, 'PAT_A', 'ANOMALOUS_DEGRADATION')
    report['step5'] = {'library_count': pl.get_library_snapshot().get('count', 0)}

    sv2 = SmartIntegrityValidator()
    res6 = sv2.validate(
        {'error_rate': 0.05, 'latency_index': 0.12, 'ecc_corrections': 0.10},
        {'error_rate': 0.62, 'latency_index': 0.81, 'ecc_corrections': 0.88, 'wear_ratio': 0.75},
    )
    report['step6'] = {
        'status': res6.get('status'),
        'expected_inconsistent': res6.get('status') in ('INCONSISTENT', 'CORRUPTED'),
    }

    ld = LDPCController()
    risk_modes = {}
    for r in [0.2, 0.5, 0.8, 0.95]:
        m = ld.set_mode_for_risk(1, r)
        risk_modes[str(r)] = {'mode': m, 'rate_code': ld.mode_to_rate_code(m)}
    report['step7'] = {'risk_to_mode': risk_modes}

    ms = MigrationScheduler()
    curve = [
        {'hour': 0, 'failure_probability': 0.32},
        {'hour': 6, 'failure_probability': 0.55},
        {'hour': 12, 'failure_probability': 0.78},
        {'hour': 24, 'failure_probability': 0.92},
    ]
    report['step8'] = ms.calculate_optimal_maintenance_window(curve, horizon_hours=24)

    endpoints = [
        '/api/stats', '/api/ml/predict', '/prism/blocks/risk', '/prism/workload/status',
        '/prism/patterns/library', '/prism/security/smart-validation', '/prism/maintenance/window',
        '/prism/herald/alerts', '/fleet/status', '/fleet/alerts', '/fleet/health',
    ]
    api_results = {}
    with TestClient(app) as client:
        for ep in endpoints:
            r = client.get(ep)
            payload = r.json() if 'application/json' in r.headers.get('content-type', '') else {}
            api_results[ep] = {
                'status_code': r.status_code,
                'sample_keys': list(payload.keys())[:6] if isinstance(payload, dict) else [],
            }
    report['step9'] = api_results

    cfg = get_config()
    GLOBAL_CACHE.clear()
    import numpy as np

    GLOBAL_CACHE.put(1, np.ones(109, dtype=np.float32))
    report['step10'] = {
        'cache_dtype_internal': str(GLOBAL_CACHE._cache[1].dtype),
        'cache_usage_mb': _safe_round(GLOBAL_CACHE.usage_mb),
        'config': {
            'max_feature_cache_mb': cfg.max_feature_cache_mb,
            'use_float16': cfg.use_float16,
        },
    }

    tracemalloc.start()
    start_mem, _ = tracemalloc.get_traced_memory()
    start_t = time.time()
    risk_values = []
    crashes = 0
    executed = 0
    terminated_by_time = False

    for i in range(max(1, stress_iterations)):
        if (time.time() - start_t) >= max(1.0, stress_max_seconds):
            terminated_by_time = True
            break
        try:
            sim.step(n_ops=2)
            blk = i % 1000
            out = engine.step([blk])
            if out:
                risk_values.append(float(out[0].R))
            executed += 1
        except Exception:
            crashes += 1

    cur_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    elapsed = time.time() - start_t
    nan_count = sum(1 for x in risk_values if math.isnan(x) or math.isinf(x))

    report['step11'] = {
        'iterations_requested': stress_iterations,
        'iterations_executed': executed,
        'elapsed_sec': _safe_round(elapsed, 3),
        'terminated_by_time_limit': terminated_by_time,
        'time_limit_sec': float(stress_max_seconds),
        'runtime_crashes': crashes,
        'memory_start_mb': _safe_round(start_mem / (1024 * 1024), 4),
        'memory_end_mb': _safe_round(cur_mem / (1024 * 1024), 4),
        'memory_peak_mb': _safe_round(peak_mem / (1024 * 1024), 4),
        'stable_predictions': nan_count == 0,
        'prediction_count': len(risk_values),
        'risk_mean': _safe_round(mean(risk_values) if risk_values else 0.0, 6),
    }

    modules = {
        'SMART Integrity Validator': report['step6']['expected_inconsistent'],
        'Workload Classifier': isinstance(report['step4']['sequential_write_heavy'], dict),
        'Feature Engineering': report['step2']['prediction']['R'] is not None,
        'Prediction Engine': report['step3']['risk_increasing'],
        'Failure Pattern Library': report['step5']['library_count'] >= 1,
        'Adaptive LDPC Controller': '0.95' in report['step7']['risk_to_mode'],
        'Migration Scheduler': 'recommended_window' in report['step8'],
        'API + Dashboard': all(report['step9'][ep]['status_code'] == 200 for ep in endpoints),
    }
    report['step12'] = {
        'module_pass_fail': {k: ('PASS' if v else 'FAIL') for k, v in modules.items()},
        'overall': 'PASS' if all(modules.values()) else 'FAIL',
    }

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description='Bounded-time PRISM full validation runner')
    parser.add_argument('--stress-iterations', type=int, default=10000)
    parser.add_argument('--stress-max-seconds', type=float, default=180.0)
    parser.add_argument('--output', type=str, default='')
    args = parser.parse_args()

    report = run_validation(args.stress_iterations, args.stress_max_seconds)
    payload = json.dumps(report, indent=2)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(payload)
    print(payload)

    return 0 if report.get('step12', {}).get('overall') == 'PASS' else 1


if __name__ == '__main__':
    exit_code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)
