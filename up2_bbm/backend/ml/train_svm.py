"""Train SVM failure predictor model."""
from __future__ import annotations
import os
import numpy as np
import joblib
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix,
)
import pandas as pd

from .feature_extractor import FEATURE_NAMES


def train_failure_predictor(
    df: pd.DataFrame,
    model_save_path: str = './ml/models/svm_failure.pkl',
) -> dict:
    """Train SVM classifier to predict block failure."""
    X = df[FEATURE_NAMES].values
    y = df['label_fail'].values

    print(f"Class balance: {np.bincount(y)}")

    # Handle class imbalance with SMOTE
    try:
        from imblearn.over_sampling import SMOTE
        smote = SMOTE(random_state=42)
        X_resampled, y_resampled = smote.fit_resample(X, y)
        print(f"After SMOTE: {np.bincount(y_resampled)}")
    except ImportError:
        print("imbalanced-learn not available, using class_weight='balanced'")
        X_resampled, y_resampled = X, y

    # Train-test split
    X_train, X_test, y_train, y_test = train_test_split(
        X_resampled, y_resampled, test_size=0.2, stratify=y_resampled, random_state=42
    )

    # Pipeline
    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('svc', SVC(
            kernel='rbf', C=10.0, gamma='scale',
            class_weight='balanced', probability=True, random_state=42,
        )),
    ])

    # Grid search
    param_grid = {
        'svc__C': [1, 10, 100],
        'svc__gamma': ['scale', 'auto', 0.01, 0.1],
    }
    grid = GridSearchCV(
        pipeline, param_grid, cv=5, scoring='f1', n_jobs=-1, verbose=0
    )
    grid.fit(X_train, y_train)
    print(f"Best params: {grid.best_params_}")

    best_model = grid.best_estimator_

    # Evaluate
    y_pred = best_model.predict(X_test)
    y_proba = best_model.predict_proba(X_test)[:, 1]

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    try:
        roc_auc = roc_auc_score(y_test, y_proba)
    except ValueError:
        roc_auc = 0.5
    cm = confusion_matrix(y_test, y_pred)

    print(f"\n=== SVM Failure Predictor Evaluation ===")
    print(f"Accuracy:  {acc:.4f}")
    print(f"Precision: {prec:.4f}")
    print(f"Recall:    {rec:.4f}")
    print(f"F1:        {f1:.4f}")
    print(f"ROC-AUC:   {roc_auc:.4f}")
    print(f"Confusion Matrix:\n{cm}")

    # Save ROC curve
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from sklearn.metrics import RocCurveDisplay

        fig, ax = plt.subplots(figsize=(6, 6))
        RocCurveDisplay.from_predictions(y_test, y_proba, ax=ax)
        ax.set_title('SVM Failure Predictor ROC Curve')
        roc_path = os.path.join(os.path.dirname(model_save_path), 'roc_curve.png')
        fig.savefig(roc_path, dpi=100, bbox_inches='tight')
        plt.close(fig)
        print(f"ROC curve saved to {roc_path}")
    except Exception as e:
        print(f"Could not save ROC curve: {e}")

    # Save model
    os.makedirs(os.path.dirname(model_save_path), exist_ok=True)
    joblib.dump(best_model, model_save_path)
    model_size = os.path.getsize(model_save_path) / 1024
    print(f"Model saved to {model_save_path} ({model_size:.1f} KB)")

    # Extract support vector count
    svc = best_model.named_steps['svc']
    n_sv = svc.n_support_.sum()

    return {
        'accuracy': round(acc, 4),
        'precision': round(prec, 4),
        'recall': round(rec, 4),
        'f1': round(f1, 4),
        'roc_auc': round(roc_auc, 4),
        'n_support_vectors': int(n_sv),
        'model_size_kb': round(model_size, 1),
    }
