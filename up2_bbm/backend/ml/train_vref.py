"""Train Vref regression model for optimal read voltage prediction."""
from __future__ import annotations
import os
import numpy as np
import joblib
from sklearn.svm import SVR
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import pandas as pd

from .feature_extractor import FEATURE_NAMES


def train_vref_predictor(
    df: pd.DataFrame,
    model_save_path: str = './ml/models/vref_regression.pkl',
) -> dict:
    """Train SVR model to predict optimal Vref shift (mV)."""
    X = df[FEATURE_NAMES].values
    y_vref = df['vref_target'].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_vref, test_size=0.2, random_state=42
    )

    pipeline = Pipeline([
        ('scaler', StandardScaler()),
        ('svr', SVR(kernel='rbf', C=5.0, epsilon=0.5)),
    ])

    # Cross-validate
    cv_scores = cross_val_score(
        pipeline, X_train, y_train, cv=5,
        scoring='neg_mean_absolute_error',
    )
    print(f"5-Fold CV MAE: {-cv_scores.mean():.3f} ± {cv_scores.std():.3f} mV")

    # Fit final model
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    print(f"\n=== Vref Regression Evaluation ===")
    print(f"MAE:  {mae:.3f} mV")
    print(f"RMSE: {rmse:.3f} mV")
    print(f"R²:   {r2:.4f}")

    # Save scatter plot
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(6, 6))
        ax.scatter(y_test, y_pred, alpha=0.3, s=10, c='steelblue')
        lims = [min(y_test.min(), y_pred.min()), max(y_test.max(), y_pred.max())]
        ax.plot(lims, lims, 'r--', linewidth=1)
        ax.set_xlabel('Actual Vref Shift (mV)')
        ax.set_ylabel('Predicted Vref Shift (mV)')
        ax.set_title(f'Vref Prediction (R²={r2:.3f})')
        scatter_path = os.path.join(os.path.dirname(model_save_path), 'vref_scatter.png')
        fig.savefig(scatter_path, dpi=100, bbox_inches='tight')
        plt.close(fig)
        print(f"Scatter plot saved to {scatter_path}")
    except Exception as e:
        print(f"Could not save scatter plot: {e}")

    # Save model
    os.makedirs(os.path.dirname(model_save_path), exist_ok=True)
    joblib.dump(pipeline, model_save_path)
    model_size = os.path.getsize(model_save_path) / 1024
    print(f"Model saved to {model_save_path} ({model_size:.1f} KB)")

    return {
        'mae': round(mae, 4),
        'rmse': round(rmse, 4),
        'r2': round(r2, 4),
        'model_size_kb': round(model_size, 1),
    }
