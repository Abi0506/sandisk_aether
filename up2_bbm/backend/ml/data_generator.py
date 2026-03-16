"""Generate synthetic NAND training dataset for ML models."""
from __future__ import annotations
import os
import numpy as np
import pandas as pd

from core.nand_physics import NANDPhysicsModel
from .feature_extractor import FEATURE_NAMES


def generate_training_dataset(
    n_blocks: int = 500,
    pe_max: int = 3000,
    n_timesteps: int = 200,
    output_path: str = './ml/data/training_data.csv',
) -> pd.DataFrame:
    """Simulate blocks through their lifetime and capture labeled training examples."""
    from math import exp
    from core.health_score import HealthScoreEngine

    hse = HealthScoreEngine()
    physics = NANDPhysicsModel(total_blocks=n_blocks, pe_max_tlc=pe_max, seed=42)

    rows = []
    rng = np.random.RandomState(123)

    for step in range(n_timesteps):
        for block in physics.blocks:
            if block.is_bad:
                continue

            # Accelerated wear: Zipf-like — some blocks wear much faster
            heat = 1 + (hash(block.pba) % 10)  # 1–10 multiplier
            n_erases = rng.randint(1, 3 + heat)
            n_reads = rng.randint(2, 8 + heat * 2)

            for _ in range(n_erases):
                physics.perform_erase(block)
                if block.is_runtime_bad:
                    break
                physics.perform_program(block)

            if block.is_bad:
                continue

            for _ in range(n_reads):
                physics.perform_read(block)

            # Extract features
            features = physics.get_block_features(block)
            hs = hse.compute_score(block)

            # Look-ahead labeling based on wear ratio and health
            wear_ratio = block.pe_count / block.pe_max
            lam = block.pe_max * 0.63
            fail_prob_now = 1 - exp(-((block.pe_count / lam) ** 2.5))
            fail_prob_future = 1 - exp(-(((block.pe_count + 100) / lam) ** 2.5))
            incremental_fail_prob = fail_prob_future - fail_prob_now

            # Multi-signal labeling: wear ratio, health score, incremental risk
            label_fail = 1 if (
                incremental_fail_prob > 0.01
                or wear_ratio > 0.6
                or hs < 40
                or block.ecc_errors_recent > 30
            ) else 0

            # Vref target
            vref_target = -15 * wear_ratio ** 1.5

            rows.append({
                FEATURE_NAMES[0]: features[0],
                FEATURE_NAMES[1]: features[1],
                FEATURE_NAMES[2]: features[2],
                FEATURE_NAMES[3]: features[3],
                FEATURE_NAMES[4]: features[4],
                FEATURE_NAMES[5]: features[5],
                'label_fail': label_fail,
                'vref_target': round(vref_target, 4),
                'block_id': block.pba,
                'step': step,
                'pe_count': block.pe_count,
                'health_score': hs,
            })

    df = pd.DataFrame(rows)

    # Print class distribution
    pos = df['label_fail'].sum()
    total = len(df)
    print(f"Dataset generated: {total} samples")
    print(f"  Positive (will fail): {pos} ({100*pos/max(1,total):.1f}%)")
    print(f"  Negative (safe):      {total-pos} ({100*(total-pos)/max(1,total):.1f}%)")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"  Saved to {output_path}")
    return df


def load_or_generate(
    path: str = './ml/data/training_data.csv',
    force_regenerate: bool = False,
) -> pd.DataFrame:
    if not force_regenerate and os.path.exists(path):
        print(f"Loading existing dataset from {path}")
        return pd.read_csv(path)
    return generate_training_dataset(output_path=path)
