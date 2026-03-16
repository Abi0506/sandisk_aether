"""Train TCN-Lite — Build sequence dataset and train temporal predictor.

Usage:
    python prism_fw/train/train_tcn.py
"""
from __future__ import annotations
import os
import sys
import numpy as np
import pandas as pd

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from prism_fw.epe.tcn_predictor import TCNLitePredictor

SIGNAL_COLUMNS = [
    'S1_ECR', 'S2_ECD', 'S3_RDA', 'S4_PLD', 'S5_VSI',
    'S6_TSS', 'S7_WLG', 'S8_CMR', 'S9_RGV', 'S10_LID', 'F_fused',
]


def build_sequence_dataset(
    df: pd.DataFrame, window: int = 32
) -> tuple[np.ndarray, np.ndarray]:
    """Build sliding-window sequence dataset from snapshot data.

    Returns:
        (X, y) where X has shape (N, window, 11) and y has shape (N,)
    """
    # Try to find signal columns (case-insensitive fallback)
    available = set(df.columns)
    cols = []
    for c in SIGNAL_COLUMNS:
        if c in available:
            cols.append(c)
        elif c.lower() in available:
            cols.append(c.lower())
        else:
            cols.append(None)

    # Fill missing columns with zeros
    valid_cols = [c for c in cols if c is not None]
    if not valid_cols:
        raise ValueError('No signal columns found in DataFrame')

    X_list: list[np.ndarray] = []
    y_list: list[float] = []

    block_col = 'block_id' if 'block_id' in df.columns else df.columns[0]
    step_col = 'step' if 'step' in df.columns else None

    for bid in df[block_col].unique():
        block_df = df[df[block_col] == bid]
        if step_col and step_col in block_df.columns:
            block_df = block_df.sort_values(step_col)

        # Build signal matrix
        signals = np.zeros((len(block_df), 11), dtype=np.float32)
        for i, c in enumerate(cols):
            if c is not None:
                signals[:, i] = block_df[c].values.astype(np.float32)

        label = int(block_df['label'].iloc[-1]) if 'label' in block_df.columns else 0

        for start in range(len(signals) - window):
            x = signals[start:start + window].copy()

            # Augmentation 1: Gaussian noise
            x += np.random.normal(0, 0.02, x.shape).astype(np.float32)
            x = np.clip(x, 0, 1)

            # Augmentation 2: Blockout (sensor dropout)
            drop_start = np.random.randint(0, max(1, window - 2))
            x[drop_start:drop_start + 2] = 0.0

            X_list.append(x)
            y_list.append(float(label))

    X = np.array(X_list, dtype=np.float32)
    y = np.array(y_list, dtype=np.float32)

    # Sequence SMOTE for minority class
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]

    if len(pos_idx) > 0 and len(pos_idx) < len(neg_idx) // 2:
        n_synth = len(neg_idx) // 2 - len(pos_idx)
        synth_X = []
        for _ in range(n_synth):
            a, b = np.random.choice(pos_idx, size=2, replace=True)
            alpha = np.random.uniform(0.3, 0.7)
            synth = alpha * X[a] + (1 - alpha) * X[b]
            synth_X.append(synth)
        X = np.concatenate([X, np.array(synth_X, dtype=np.float32)])
        y = np.concatenate([y, np.ones(n_synth, dtype=np.float32)])

    return X, y


if __name__ == '__main__':
    print('=' * 50)
    print('TCN-Lite Training Pipeline')
    print('=' * 50)

    # Try to generate data from existing training pipeline
    try:
        from prism_fw.train.generate_training_data import generate_training_data
        print('\n[1/2] Generating training data...')
        data_path = generate_training_data(n_lifecycles=4000)
        df = pd.read_csv(data_path)
    except Exception as e:
        print(f'[1/2] Data generation failed ({e}), creating synthetic dataset...')
        # Create synthetic dataset for training
        rng = np.random.default_rng(42)
        n_blocks = 200
        n_steps = 50
        records = []
        for bid in range(n_blocks):
            wear = rng.uniform(0, 1)
            label = 1 if wear > 0.7 else 0
            for step in range(n_steps):
                t = step / n_steps
                rec = {
                    'block_id': bid, 'step': step, 'label': label,
                    'S1_ECR': wear * t + rng.normal(0, 0.05),
                    'S2_ECD': wear * t * 0.8 + rng.normal(0, 0.03),
                    'S3_RDA': rng.uniform(0, 0.3),
                    'S4_PLD': wear * t * 0.5 + rng.normal(0, 0.02),
                    'S5_VSI': rng.uniform(0, 0.2),
                    'S6_TSS': rng.uniform(0, 0.4),
                    'S7_WLG': wear * t * 0.3,
                    'S8_CMR': rng.uniform(0, 0.1),
                    'S9_RGV': rng.uniform(0, 0.15),
                    'S10_LID': wear * t * 0.6 + rng.normal(0, 0.04),
                    'F_fused': wear * t * 0.7 + rng.normal(0, 0.03),
                }
                records.append(rec)
        df = pd.DataFrame(records)

    print(f'\n[2/2] Building sequences and training TCN...')
    X, y = build_sequence_dataset(df)
    print(f'  Dataset: X={X.shape}, y={y.shape}')
    print(f'  Class balance: pos={int(y.sum())}, neg={int(len(y) - y.sum())}')

    out_path = os.path.join(_project_root, 'prism_fw', 'models', 'tcn_lite.npz')
    TCNLitePredictor.train_and_save(X, y, out_path=out_path, epochs=60)
    print(f'\nTCN training complete. Model saved to {out_path}')
