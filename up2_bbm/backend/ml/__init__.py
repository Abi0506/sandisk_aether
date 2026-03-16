"""ML module — convenience entry point for full training pipeline."""
from __future__ import annotations
import os
import sys


def run_full_ml_pipeline(total_blocks: int = 500, force_retrain: bool = False) -> dict:
    """
    One-call function that generates data, trains both models,
    and returns the initialized inference engine.
    """
    from .data_generator import load_or_generate
    from .train_svm import train_failure_predictor
    from .train_vref import train_vref_predictor
    from .inference import TinyMLInferenceEngine

    os.makedirs('./ml/models', exist_ok=True)
    os.makedirs('./ml/data', exist_ok=True)

    svm_path = './ml/models/svm_failure.pkl'
    vref_path = './ml/models/vref_regression.pkl'

    svm_metrics = {}
    vref_metrics = {}

    if force_retrain or not os.path.exists(svm_path):
        print("=== Generating synthetic NAND training data ===")
        df = load_or_generate('./ml/data/training_data.csv', force_retrain)
        print(f"Dataset: {len(df)} samples")

        print("\n=== Training SVM Failure Predictor ===")
        svm_metrics = train_failure_predictor(df, svm_path)
        print(f"SVM F1: {svm_metrics['f1']:.3f}, ROC-AUC: {svm_metrics['roc_auc']:.3f}")

        print("\n=== Training Vref Regression Model ===")
        vref_metrics = train_vref_predictor(df, vref_path)
        print(f"Vref MAE: {vref_metrics['mae']:.3f} mV, R²: {vref_metrics['r2']:.3f}")
    else:
        print("Loading existing trained models...")

    engine = TinyMLInferenceEngine(svm_path, vref_path)
    print("TinyML engine ready.")
    return {'engine': engine, 'svm_metrics': svm_metrics, 'vref_metrics': vref_metrics}


if __name__ == '__main__':
    force = '--force-retrain' in sys.argv
    run_full_ml_pipeline(force_retrain=force)
