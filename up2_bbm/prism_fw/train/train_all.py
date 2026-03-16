"""Train All PRISM-FW Models — orchestrator script.

Runs generate_training_data → train_qdf → train_ifad in sequence.
"""
from __future__ import annotations
import os
import sys
import time

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


def train_all(n_lifecycles: int = 3000) -> None:
    """Run the full PRISM-FW training pipeline."""
    from prism_fw.train.generate_training_data import generate_training_data
    from prism_fw.train.train_qdf import train_qdf
    from prism_fw.train.train_ifad import train_ifad

    print("=" * 60)
    print("PRISM-FW Model Training Pipeline")
    print("=" * 60)

    t0 = time.time()

    # Step 1: Generate training data
    print("\n[1/3] Generating training data...")
    data_path = generate_training_data(n_lifecycles=n_lifecycles)

    # Step 2: Train QDF
    print("\n[2/3] Training Quantized Decision Forest...")
    qdf_result = train_qdf(data_path=data_path)

    # Step 3: Train IFAD
    print("\n[3/3] Training Isolation Forest Anomaly Detector...")
    ifad_result = train_ifad(data_path=data_path)

    elapsed = time.time() - t0
    print("\n" + "=" * 60)
    print(f"Training complete in {elapsed:.1f}s")
    print(f"  QDF ROC-AUC: {qdf_result['roc_auc']:.4f}")
    print(f"  IFAD threshold: {ifad_result['threshold']:.2f}")
    print("=" * 60)


if __name__ == '__main__':
    train_all()
