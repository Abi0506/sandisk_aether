import numpy as np
import math

try:
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    _SKL = True
except ImportError:
    _SKL = False

class IFADPredictor:
    """
    Isolation Forest Anomaly Detector with:
      - Online reservoir sampling for healthy block patterns
      - Periodic refit (every 50 steps) using the reservoir
      - Shannon entropy anomaly complement
      - Blended score: 70% isolation + 30% entropy
    """
    RESERVOIR_MAX = 512
    REFIT_EVERY   = 50

    def __init__(self, model_path: str = None):
        self._reservoir = []
        self._healthy_buffer = self._reservoir
        self._scaler    = StandardScaler() if _SKL else None
        self._model     = None
        self._loaded    = False
        self._step      = 0
        if _SKL:
            self._fit_initial()

    def _fit_initial(self):
        """Fit on random healthy-looking data so the model is immediately usable."""
        np.random.seed(0)
        X = np.random.normal(0.2, 0.1, (200, 10)).clip(0, 1)
        Xs = self._scaler.fit_transform(X)
        self._model = IsolationForest(
            n_estimators=200, contamination=0.03,
            max_samples=min(256, len(X)), random_state=42
        ).fit(Xs)
        self._loaded = True

    def push_healthy(self, signal_vec: np.ndarray):
        """Add a healthy-block signal snapshot to the reservoir."""
        arr = np.array(signal_vec[:10], dtype=np.float32)
        if len(self._reservoir) < self.RESERVOIR_MAX:
            self._reservoir.append(arr)
        else:
            idx = np.random.randint(0, self.RESERVOIR_MAX)
            self._reservoir[idx] = arr

    def add_healthy_sample(self, feature_vector: list[float]) -> None:
        """Backward-compatible alias for older call sites/tests."""
        self.push_healthy(np.array(feature_vector[:10], dtype=np.float32))

    def maybe_refit(self, min_samples: int = 100) -> bool:
        """Refit the IsolationForest every REFIT_EVERY calls if enough samples."""
        self._step += 1
        if self._step % self.REFIT_EVERY != 0:
            return False
        if len(self._reservoir) < min_samples:
            return False
        if not _SKL:
            return False
        X = np.array(self._reservoir)
        Xs = self._scaler.fit_transform(X)
        self._model = IsolationForest(
            n_estimators=200, contamination=0.03,
            max_samples=min(256, len(X)), random_state=42
        ).fit(Xs)
        self._loaded = True
        print(f'[IFAD] Refitted on {len(X)} healthy samples')
        return True

    @staticmethod
    def compute_signal_entropy(signal_vec: np.ndarray) -> float:
        """
        Normalized Shannon entropy anomaly score.
        Uniform signals (all ~0.1) score HIGH anomaly.
        Highly concentrated signals also score high.
        Normal mixed signals score LOW.
        Returns float in [0, 1].
        """
        s = np.clip(np.array(signal_vec[:10], dtype=float), 1e-9, 1.0)
        s_norm = s / s.sum()
        H = -float(np.sum(s_norm * np.log2(s_norm + 1e-12)))
        H_max = math.log2(len(s_norm)) if len(s_norm) > 1 else 1.0
        H_norm = H / H_max if H_max > 0 else 0.0
        # Both extremes anomalous; midpoint (0.5) is normal
        return float(np.clip(abs(H_norm - 0.5) * 2.0, 0.0, 1.0))

    def predict(self, signal_vec: np.ndarray) -> float:
        """Returns blended anomaly score in [0, 1]."""
        arr = np.array(signal_vec[:10], dtype=np.float32).reshape(1, -1)
        p_entropy = self.compute_signal_entropy(signal_vec)

        if self._loaded and _SKL and self._model is not None:
            try:
                Xs = self._scaler.transform(arr)
                raw_score = self._model.score_samples(Xs)[0]
                # score_samples: more negative = more anomalous
                # normalize to [0, 1]: typical range [-0.6, 0.1]
                p_isolation = float(np.clip((-raw_score - 0.1) / 0.5, 0.0, 1.0))
            except Exception:
                p_isolation = 0.0
        else:
            p_isolation = 0.0

        return float(np.clip(0.70 * p_isolation + 0.30 * p_entropy, 0.0, 1.0))

    def anomaly_score(self, signal_vec) -> float:
        """Backward-compatible API used by older PRISM engine call sites."""
        return self.predict(np.array(signal_vec[:10], dtype=np.float32))
