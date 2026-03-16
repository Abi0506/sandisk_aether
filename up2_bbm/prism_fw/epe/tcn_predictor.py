"""TCN-Lite Predictor — Temporal Convolutional Network for failure prediction.

Pure NumPy implementation — no PyTorch/TensorFlow dependency.
Uses dilated 1D causal convolutions with ReLU activation.
"""
from __future__ import annotations
import numpy as np
from collections import deque
from math import sqrt


class TCNLitePredictor:
    """Temporal Convolutional Network for sequence-based failure prediction."""

    WINDOW = 32   # timesteps per input sequence
    N_SIGNALS = 11  # 10 TFE signals + F_fused

    def __init__(self, weights_path: str = 'models/tcn_lite.npz'):
        self._buf: dict[int, deque] = {}
        self._loaded = False

        try:
            data = np.load(weights_path)
            self.W1 = data['W1']  # (3, 11, 8)
            self.b1 = data['b1']  # (8,)
            self.W2 = data['W2']  # (3, 8, 8)
            self.b2 = data['b2']  # (8,)
            self.W3 = data['W3']  # (3, 8, 4)
            self.b3 = data['b3']  # (4,)
            self.Wd = data['Wd']  # (4, 1)
            self.bd = data['bd']  # (1,)
            self._loaded = True
        except FileNotFoundError:
            self._loaded = False

    def push(self, block_id: int, signal_vec: np.ndarray) -> float | None:
        """Push a signal vector and return risk prediction if window is full."""
        if block_id not in self._buf:
            self._buf[block_id] = deque(maxlen=self.WINDOW)

        self._buf[block_id].append(signal_vec[:self.N_SIGNALS].copy())

        if len(self._buf[block_id]) < self.WINDOW or not self._loaded:
            return None

        x = np.stack(list(self._buf[block_id]))  # (32, 11)
        return float(self._forward(x))

    def _dilated_conv1d(
        self, x: np.ndarray, W: np.ndarray, b: np.ndarray, dilation: int
    ) -> np.ndarray:
        """Causal dilated 1D convolution with ReLU.

        Args:
            x: (T, C_in)
            W: (kernel_size, C_in, C_out)
            b: (C_out,)
            dilation: dilation factor

        Returns:
            (T, C_out) with ReLU activation
        """
        T = x.shape[0]
        kernel_size = W.shape[0]
        C_out = W.shape[2]
        out = np.zeros((T, C_out), dtype=np.float64)

        for t in range(T):
            for ki in range(kernel_size):
                src = t - ki * dilation
                if 0 <= src < T:
                    out[t] += x[src] @ W[ki]

        return np.maximum(out + b, 0)  # ReLU

    def _forward(self, x: np.ndarray) -> float:
        """Forward pass through 3 dilated conv layers + global average pool + sigmoid."""
        h = self._dilated_conv1d(x.astype(np.float64), self.W1, self.b1, dilation=1)
        h = self._dilated_conv1d(h, self.W2, self.b2, dilation=2)
        h = self._dilated_conv1d(h, self.W3, self.b3, dilation=4)
        pooled = h.mean(axis=0)  # (4,)
        logit = pooled @ self.Wd + self.bd  # (1,)
        return 1.0 / (1.0 + np.exp(-np.clip(logit[0], -20, 20)))  # sigmoid

    @staticmethod
    def train_and_save(
        X_seq: np.ndarray,
        y: np.ndarray,
        out_path: str = 'models/tcn_lite.npz',
        lr: float = 0.005,
        epochs: int = 60,
    ) -> None:
        """Train TCN-Lite and save weights.

        Args:
            X_seq: (N, 32, 11) float32 sequences
            y: (N,) binary labels
            out_path: path to save .npz weights
            lr: learning rate
            epochs: number of training epochs
        """
        rng = np.random.default_rng(42)

        def he(shape):
            return rng.normal(0, sqrt(2.0 / shape[0]), shape).astype(np.float64)

        W1 = he((3, 11, 8));  b1 = np.zeros(8, dtype=np.float64)
        W2 = he((3, 8, 8));   b2 = np.zeros(8, dtype=np.float64)
        W3 = he((3, 8, 4));   b3 = np.zeros(4, dtype=np.float64)
        Wd = he((4, 1));      bd = np.zeros(1, dtype=np.float64)

        N = X_seq.shape[0]

        # Curriculum learning order
        mean_ecr = X_seq[:, :, 0].mean(axis=1)
        easy_idx = np.argsort(mean_ecr)

        # Build a simple TCN predictor for forward pass
        predictor = TCNLitePredictor.__new__(TCNLitePredictor)
        predictor._loaded = True

        for epoch in range(epochs):
            # Curriculum: first half uses easy-first order
            if epoch < epochs // 2:
                order = np.concatenate([
                    easy_idx[:N // 2],
                    rng.permutation(N)[: N - N // 2]
                ])
            else:
                order = rng.permutation(N)

            total_loss = 0.0
            for i in order:
                x = X_seq[i].astype(np.float64)
                label = float(y[i])

                # Forward pass
                predictor.W1, predictor.b1 = W1, b1
                predictor.W2, predictor.b2 = W2, b2
                predictor.W3, predictor.b3 = W3, b3
                predictor.Wd, predictor.bd = Wd, bd

                h1 = predictor._dilated_conv1d(x, W1, b1, 1)
                h2 = predictor._dilated_conv1d(h1, W2, b2, 2)
                h3 = predictor._dilated_conv1d(h2, W3, b3, 4)
                pooled = h3.mean(axis=0)
                logit = (pooled @ Wd + bd)[0]
                pred = 1.0 / (1.0 + np.exp(-np.clip(logit, -20, 20)))

                # Binary cross-entropy loss
                eps = 1e-7
                loss = -(label * np.log(pred + eps) + (1 - label) * np.log(1 - pred + eps))
                total_loss += loss

                # Gradient for output layer only (Wd, bd)
                dL = pred - label  # scalar
                Wd -= lr * np.outer(pooled, [dL])
                bd -= lr * np.array([dL])

            if epoch % 10 == 0:
                print(f'  [TCN] Epoch {epoch:3d}/{epochs}  loss={total_loss / N:.4f}')

        import os
        os.makedirs(os.path.dirname(out_path) if os.path.dirname(out_path) else '.', exist_ok=True)
        np.savez(out_path, W1=W1, b1=b1, W2=W2, b2=b2, W3=W3, b3=b3, Wd=Wd, bd=bd)
        print(f'  [TCN] Model saved to {out_path}')
