"""Canonical model serving contract for PRISM-FW."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Dict

import joblib
import numpy as np

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODELS_DIR = os.path.join(_PROJECT_ROOT, 'models')
_MANIFEST_PATH = os.path.join(_MODELS_DIR, 'manifest.json')

_CANONICAL_SIGNAL_ORDER = [
    'PE_cycles', 'health_score', 'vref_shift', 'error_count',
    'wear_ratio', 'latency_ns', 'ecc_rate', 'rber', 'program_time',
    'p99_latency', 'erase_time', 'vref_drift', 'temperature',
    'power_noise', 'retention_hours', 'latency_index',
    'ecc_rate_dot', 'rber_dot', 'wear_dot',
]


def _default_manifest() -> dict:
    return {
        'models': [
            {
                'name': 'rf_calibrated',
                'version': 'latest-rf',
                'path': 'rf_calibrated.pkl',
                'schema_hash': 'signals-v1',
            },
            {
                'name': 'gb_calibrated',
                'version': 'latest-gb',
                'path': 'gb_calibrated.pkl',
                'schema_hash': 'signals-v1',
            },
        ]
    }


def _load_manifest() -> dict:
    if os.path.exists(_MANIFEST_PATH):
        with open(_MANIFEST_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    m = _default_manifest()
    os.makedirs(_MODELS_DIR, exist_ok=True)
    with open(_MANIFEST_PATH, 'w', encoding='utf-8') as f:
        json.dump(m, f, indent=2)
    return m


@lru_cache(maxsize=1)
def _load_models() -> dict:
    manifest = _load_manifest()
    out = {'manifest': manifest, 'rf': None, 'gb': None}
    for item in manifest.get('models', []):
        name = item.get('name', '')
        path = os.path.join(_MODELS_DIR, item.get('path', ''))
        if not os.path.exists(path):
            continue
        try:
            mdl = joblib.load(path)
            if name == 'rf_calibrated':
                out['rf'] = (mdl, item.get('version', 'unknown'))
            if name == 'gb_calibrated':
                out['gb'] = (mdl, item.get('version', 'unknown'))
        except Exception:
            continue
    return out


def _extract_top_features(block_signals: Dict, k: int = 3) -> list:
    vals = sorted(block_signals.items(), key=lambda kv: abs(float(kv[1])), reverse=True)
    return [(n, float(v)) for n, v in vals[:k]]


def _infer_expected_dim(model_obj) -> int | None:
    try:
        if hasattr(model_obj, 'n_features_in_'):
            return int(model_obj.n_features_in_)
        if hasattr(model_obj, 'named_steps'):
            for step in model_obj.named_steps.values():
                if hasattr(step, 'n_features_in_'):
                    return int(step.n_features_in_)
    except Exception:
        return None
    return None


def _vectorize_signals(block_signals: Dict, expected_dim: int | None) -> np.ndarray:
    base = [float(block_signals.get(name, 0.0)) for name in _CANONICAL_SIGNAL_ORDER]
    extras = [
        float(v)
        for k, v in sorted(block_signals.items())
        if k not in _CANONICAL_SIGNAL_ORDER
    ]
    vec = base + extras

    if expected_dim is None:
        expected_dim = len(vec)

    if len(vec) < expected_dim:
        vec.extend([0.0] * (expected_dim - len(vec)))
    elif len(vec) > expected_dim:
        vec = vec[:expected_dim]

    return np.array([vec], dtype=np.float32)


def predict(block_signals: Dict, model_version: str = 'latest') -> Dict:
    """Canonical prediction API.

    Returns:
      {
        "risk": float,
        "model_version": str,
        "confidence": float,
        "top_features": [(name, value), ...]
      }
    """
    models = _load_models()
    dims = []
    if models['rf'] is not None:
        dims.append(_infer_expected_dim(models['rf'][0]))
    if models['gb'] is not None:
        dims.append(_infer_expected_dim(models['gb'][0]))
    dims = [d for d in dims if d is not None]
    expected_dim = int(max(dims)) if dims else None
    feature_values = _vectorize_signals(block_signals, expected_dim)

    p_rf = None
    p_gb = None
    used_versions = []

    if models['rf'] is not None and model_version in ('latest', models['rf'][1], 'latest-rf'):
        p_rf = float(models['rf'][0].predict_proba(feature_values)[0][1])
        used_versions.append(models['rf'][1])
    if models['gb'] is not None and model_version in ('latest', models['gb'][1], 'latest-gb'):
        p_gb = float(models['gb'][0].predict_proba(feature_values)[0][1])
        used_versions.append(models['gb'][1])

    if p_rf is None and p_gb is None:
        risk = float(np.clip(np.mean(feature_values) * 0.5, 0.0, 1.0))
        confidence = 0.4
        resolved_version = 'fallback'
    elif p_rf is None:
        risk = p_gb
        confidence = 0.75
        resolved_version = used_versions[0] if used_versions else 'gb-only'
    elif p_gb is None:
        risk = p_rf
        confidence = 0.75
        resolved_version = used_versions[0] if used_versions else 'rf-only'
    else:
        risk = 0.55 * p_rf + 0.45 * p_gb
        confidence = 0.90
        resolved_version = '+'.join(used_versions)

    return {
        'risk': float(np.clip(risk, 0.0, 1.0)),
        'model_version': resolved_version,
        'confidence': float(confidence),
        'top_features': _extract_top_features(block_signals, 3),
    }
