"""Train Isolation Forest Anomaly Detector (IFAD) for PRISM-FW.

Trained exclusively on healthy-block telemetry (label=0, low risk).
Detects novel failure modes not captured by QDF training data.
Uses StandardScaler to normalize features before isolation.
"""
from __future__ import annotations
import os
import sys
import numpy as np
import pandas as pd
import joblib

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


def train_ifad(data_path: str = None, model_dir: str = None) -> dict:
    """Train the Isolation Forest anomaly detector.

    Args:
        data_path: Path to training_data.csv
        model_dir: Output directory for model artifacts

    Returns:
        Dict with model info and calibration results
    """
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    if data_path is None:
        data_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'training_data.csv')
    if model_dir is None:
        model_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models')
    os.makedirs(model_dir, exist_ok=True)

    print("Loading training data...")
    df = pd.read_csv(data_path)

    signal_cols = ['S1_ECR', 'S2_ECD', 'S3_RDA', 'S4_PLD', 'S5_VSI',
                   'S6_TSS', 'S7_WLG', 'S8_CMR', 'S9_RGV', 'S10_LID']

    # Select only healthy samples (label=0) at LOW wear (ECR < 0.4)
    # This ensures the IsolationForest learns "normal early-wear" patterns,
    # making high-wear and near-failure signatures genuinely anomalous
    healthy_df = df[(df['label'] == 0) & (df['S1_ECR'] < 0.4)]
    failing_df = df[df['label'] == 1]

    print(f"Healthy low-wear samples: {len(healthy_df)}")
    print(f"Failing samples: {len(failing_df)}")

    X_healthy = healthy_df[signal_cols].values

    # Scale features (critical — raw signals span vastly different ranges)
    scaler = StandardScaler()
    X_healthy_scaled = scaler.fit_transform(X_healthy)

    # Train Isolation Forest with more capacity
    print("Training Isolation Forest...")
    iforest = IsolationForest(
        n_estimators=200,
        contamination=0.03,
        max_samples=min(1024, len(X_healthy_scaled)),
        random_state=42,
    )
    iforest.fit(X_healthy_scaled)

    # Calibrate: compute score bounds on healthy data
    healthy_scores = iforest.score_samples(X_healthy_scaled)
    score_min = float(np.min(healthy_scores))
    score_max = float(np.max(healthy_scores))
    print(f"Score range (healthy): [{score_min:.4f}, {score_max:.4f}]")

    # Evaluate on failing samples
    if len(failing_df) > 0:
        X_failing = failing_df[signal_cols].values
        X_failing_scaled = scaler.transform(X_failing)
        failing_scores = iforest.score_samples(X_failing_scaled)

        # Normalize and invert (lower isolation score → higher anomaly)
        span = score_max - score_min
        if span == 0:
            span = 1.0

        healthy_anomaly = np.clip(1.0 - (healthy_scores - score_min) / span, 0, 1)
        failing_anomaly = np.clip(1.0 - (failing_scores - score_min) / span, 0, 1)

        print(f"Healthy mean anomaly: {np.mean(healthy_anomaly):.4f} ± {np.std(healthy_anomaly):.4f}")
        print(f"Failing mean anomaly: {np.mean(failing_anomaly):.4f} ± {np.std(failing_anomaly):.4f}")
        print(f"Separation: {np.mean(failing_anomaly) - np.mean(healthy_anomaly):.4f}")

        # Find optimal threshold: maximize F1, but require FPR < 0.3
        best_threshold = 0.5
        best_f1 = 0.0
        thresholds = np.arange(0.01, 1.0, 0.01)
        for t in thresholds:
            tp = np.sum(failing_anomaly > t)
            fp = np.sum(healthy_anomaly > t)
            fn = np.sum(failing_anomaly <= t)
            precision = tp / max(1, tp + fp)
            recall = tp / max(1, tp + fn)
            fpr = fp / max(1, len(healthy_anomaly))
            f1 = 2 * precision * recall / max(1e-9, precision + recall)
            if f1 > best_f1 and fpr < 0.3:
                best_f1 = f1
                best_threshold = t

        recall_at_thresh = np.mean(failing_anomaly > best_threshold)
        fpr_at_thresh = np.mean(healthy_anomaly > best_threshold)
        print(f"Calibrated threshold: {best_threshold:.2f} (F1: {best_f1:.3f}, "
              f"recall: {recall_at_thresh:.3f}, FPR: {fpr_at_thresh:.3f})")
    else:
        best_threshold = 0.5

    # Save with subsample for future refit
    data_sample = X_healthy_scaled[::max(1, len(X_healthy_scaled) // 1000)]

    model_path = os.path.join(model_dir, 'ifad_model.pkl')
    joblib.dump({
        'model': iforest,
        'scaler': scaler,
        'score_min': score_min,
        'score_max': score_max,
        'threshold': best_threshold,
        'signal_cols': signal_cols,
        'data_sample': data_sample,
    }, model_path)
    print(f"\nModel saved to: {model_path}")
    print(f"Model size: {os.path.getsize(model_path) / 1024:.1f} KB")

    return {
        'model_path': model_path,
        'score_min': score_min,
        'score_max': score_max,
        'threshold': best_threshold,
    }


if __name__ == '__main__':
    train_ifad()
