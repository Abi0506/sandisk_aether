"""Quantized Decision Forest — 16-tree RandomForest with 8-bit quantization."""
from __future__ import annotations
import os
import numpy as np


class QDFPredictor:
    """Quantized Decision Forest predictor.

    Uses sklearn RandomForestClassifier trained offline. During inference,
    applies 8-bit fixed-point quantization for firmware-compatible prediction.

    Input: 12-dim feature vector [S1..S10, beta, slope]
    Output: P_QDF ∈ [0, 1] — failure probability
    """

    def __init__(self, model_path: str = None):
        self._model = None
        self._scaler = None
        self._loaded = False

        if model_path and os.path.exists(model_path):
            self._load(model_path)

    def _load(self, model_path: str) -> None:
        """Load trained model from pickle file."""
        import joblib
        data = joblib.load(model_path)
        self._model = data['model']
        self._scaler = data['scaler']
        self._feature_cols = data.get('feature_cols', [])
        self._loaded = True

    def is_loaded(self) -> bool:
        return self._loaded

    def predict_prob(self, feature_vector: list[float]) -> float:
        """Predict failure probability using quantized inference.

        Args:
            feature_vector: feature list matching training feature_cols length

        Returns:
            Failure probability in [0, 1]
        """
        if not self._loaded:
            return 0.0

        features = np.array(feature_vector, dtype=np.float64).reshape(1, -1)

        # Scale features
        if self._scaler is not None:
            features = self._scaler.transform(features)

        # Scale-aware int8 quantization: map the scaler's effective range to [-128, 127]
        # After StandardScaler, ~99.7% of values fall in [-3, 3]. Use that range.
        scale_range = 3.0
        quantized = np.clip(np.round(features * (127.0 / scale_range)), -128, 127).astype(np.int8)
        dequantized = quantized.astype(np.float64) * (scale_range / 127.0)

        # Predict
        proba = self._model.predict_proba(dequantized)
        if proba.shape[1] >= 2:
            return float(proba[0, 1])
        return float(proba[0, 0])

    def predict_prob_float(self, feature_vector: list[float]) -> float:
        """Full-precision prediction (no quantization)."""
        if not self._loaded:
            return 0.0

        features = np.array(feature_vector, dtype=np.float64).reshape(1, -1)
        if self._scaler is not None:
            features = self._scaler.transform(features)

        proba = self._model.predict_proba(features)
        if proba.shape[1] >= 2:
            return float(proba[0, 1])
        return float(proba[0, 0])

    def get_feature_importances(self) -> list[float]:
        """Return feature importances from the trained model."""
        if not self._loaded:
            return [0.0] * 12
        return list(self._model.feature_importances_)
