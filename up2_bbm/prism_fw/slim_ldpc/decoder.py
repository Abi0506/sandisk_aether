"""SLIM-LDPC Codec & Decoder — Enhanced with adaptive rate control.

Contains:
  SLIMLDPCCodec  — Original min-sum BP encoder/decoder
  SLIMLDPCDecoder — New adaptive-rate decoder with saturation detection
"""
from __future__ import annotations
import numpy as np
from collections import deque


class SLIMLDPCCodec:
    """Original SLIM-LDPC encoder/decoder using integer min-sum belief propagation.

    Modes:
        'normal':    n=128, k=112, rate=7/8, H=16x128, max_iter=12
        'high_risk': n=128, k=96,  rate=3/4, H=32x128, max_iter=20
    """

    def __init__(self, mode: str = "normal", seed: int = 42):
        self._mode = mode
        self._rng = np.random.RandomState(seed)

        if mode == "normal":
            self.n = 128
            self.k = 112
            self.m = 16
            self.max_iterations = 12
        else:
            self.n = 128
            self.k = 96
            self.m = 32
            self.max_iterations = 20

        self.rate = self.k / self.n
        self.H = self._build_qc_matrix()
        self._last_iterations_used = 0
        self._last_syndrome_weight = 0

    def _build_qc_matrix(self) -> np.ndarray:
        H = np.zeros((self.m, self.n), dtype=np.int8)
        row_weight = 6
        for row in range(self.m):
            base_cols = []
            for j in range(row_weight):
                col = (row * 7 + j * (self.n // row_weight) + j * 3) % self.n
                base_cols.append(col)
            used = set()
            for c in base_cols:
                while c in used:
                    c = (c + 1) % self.n
                used.add(c)
                H[row, c] = 1
        return H

    def encode(self, data_bits: bytes) -> bytes:
        if len(data_bits) < self.k:
            data_bits = data_bits + bytes(self.k - len(data_bits))

        codeword = np.zeros(self.n, dtype=np.int8)
        for i in range(self.k):
            codeword[i] = data_bits[i] & 1

        H_data = self.H[:, :self.k]
        syndrome = np.dot(H_data, codeword[:self.k].astype(np.int32)) % 2

        parity_bits = self.n - self.k
        for i in range(min(parity_bits, self.m)):
            codeword[self.k + i] = int(syndrome[i])

        return bytes(codeword)

    def decode(self, channel_llr: list[int]) -> tuple[bool, bytes, int, int]:
        n = self.n
        m = self.m

        llr = np.array([max(-8, min(8, v)) for v in channel_llr[:n]], dtype=np.int8)
        if len(llr) < n:
            llr = np.concatenate([llr, np.zeros(n - len(llr), dtype=np.int8)])

        r_msg = np.zeros((m, n), dtype=np.int16)
        q_msg = np.zeros((m, n), dtype=np.int16)

        for i in range(m):
            for j in range(n):
                if self.H[i, j]:
                    q_msg[i, j] = int(llr[j])

        iterations_used = 0
        decoded = np.zeros(n, dtype=np.int8)

        for iteration in range(self.max_iterations):
            iterations_used = iteration + 1

            for i in range(m):
                check_nodes = np.where(self.H[i] == 1)[0]
                for j in check_nodes:
                    others = [q_msg[i, jj] for jj in check_nodes if jj != j]
                    if not others:
                        r_msg[i, j] = 0
                        continue
                    sign = 1
                    min_abs = 127
                    for val in others:
                        if val < 0:
                            sign *= -1
                            min_abs = min(min_abs, -val)
                        elif val > 0:
                            min_abs = min(min_abs, val)
                        else:
                            min_abs = 0
                    r_msg[i, j] = np.int16(sign * min_abs)

            for j in range(n):
                check_rows = np.where(self.H[:, j] == 1)[0]
                total = int(llr[j])
                for i in check_rows:
                    total += int(r_msg[i, j])
                total = max(-127, min(127, total))

                for i in check_rows:
                    q_msg[i, j] = np.int16(max(-127, min(127, total - int(r_msg[i, j]))))

                decoded[j] = 1 if total < 0 else 0

            syndrome = np.dot(self.H, decoded.astype(np.int32)) % 2
            syndrome_weight = int(np.sum(syndrome))

            if syndrome_weight == 0:
                self._last_iterations_used = iterations_used
                self._last_syndrome_weight = 0
                return True, bytes(decoded[:self.k]), 0, iterations_used

        self._last_iterations_used = iterations_used
        self._last_syndrome_weight = int(syndrome_weight)
        return False, bytes(decoded[:self.k]), int(syndrome_weight), iterations_used

    def get_last_iteration_depth(self) -> float:
        return self._last_iterations_used / self.max_iterations

    def get_last_syndrome_weight(self) -> int:
        return self._last_syndrome_weight


# ---------------------------------------------------------------------------
# SLIMLDPCDecoder — Adaptive-rate decoder with saturation detection
# ---------------------------------------------------------------------------

class SLIMLDPCDecoder:
    """Adaptive LDPC decoder with risk-tier-driven code rate switching.

    Provides S10 sub-signals: lid_signal, syndrome_signal, saturation_signal.
    """

    RATE_CONFIG = {
        0: {'n': 128, 'k': 112, 'max_iter': 12, 'mode': 'hard'},
        1: {'n': 128, 'k': 112, 'max_iter': 12, 'mode': 'hard'},
        2: {'n': 128, 'k': 104, 'max_iter': 16, 'mode': 'norm_ms'},
        3: {'n': 128, 'k': 96,  'max_iter': 20, 'mode': 'hard'},
        4: {'n': 128, 'k': 80,  'max_iter': 24, 'mode': 'soft'},
    }
    RATE_NAMES = {0: '7/8', 1: '7/8', 2: '13/16', 3: '3/4', 4: '5/8'}

    def __init__(self):
        self.n = 128
        self.k = 112
        self.max_iter = 12
        self.mode = 'hard'
        self.rate_code = 0
        self.rate_name = '7/8'
        self._H_rows: list[list[int]] = []
        self.last_iteration_count = 0
        self.syndrome_weight = 0
        self.saturation_flag = False
        self._syndrome_history: deque = deque(maxlen=10)

        self.set_risk_tier(0)

    def set_risk_tier(self, tier: int, beta_phase: str = 'STABLE') -> None:
        """Reconfigure code rate based on AMPE risk tier."""
        cfg = self.RATE_CONFIG[min(tier, 4)]
        self.n = cfg['n']
        self.k = cfg['k']
        self.max_iter = cfg['max_iter']
        self.mode = cfg['mode']
        self.rate_code = min(tier, 4)
        self.rate_name = self.RATE_NAMES[self.rate_code]
        self._rebuild_H()

    def _rebuild_H(self) -> None:
        """Rebuild sparse parity-check matrix rows."""
        m = self.n - self.k
        rng = np.random.RandomState(self.n * 1000 + self.k)
        self._H_rows = []
        for _ in range(m):
            cols = sorted(rng.choice(self.n, size=3, replace=False).tolist())
            self._H_rows.append(cols)

    def decode(self, received: np.ndarray) -> tuple[np.ndarray, bool]:
        """Bit-flip decoder with syndrome tracking.

        Args:
            received: (n,) int array of received bits

        Returns:
            (decoded_bits, success)
        """
        r = received.copy().astype(int)
        self._syndrome_history.clear()

        for i in range(self.max_iter):
            # Compute syndrome
            syndromes = []
            for row_cols in self._H_rows:
                s = sum(r[c] for c in row_cols) % 2
                syndromes.append(s)
            sw = sum(syndromes)
            self._syndrome_history.append(sw)

            # Saturation check
            if len(self._syndrome_history) >= 5:
                if self._syndrome_history[-1] >= self._syndrome_history[-5]:
                    self.saturation_flag = True
                else:
                    self.saturation_flag = False

            if sw == 0:
                self.last_iteration_count = i + 1
                self.syndrome_weight = 0
                return r, True

            # Bit flip: count violations per bit
            violations = np.zeros(self.n, dtype=int)
            for row_idx, row_cols in enumerate(self._H_rows):
                if syndromes[row_idx]:
                    for c in row_cols:
                        violations[c] += 1
            flip_bit = int(np.argmax(violations))
            r[flip_bit] ^= 1

        self.last_iteration_count = self.max_iter
        self.syndrome_weight = sw
        return r, sw == 0

    @property
    def lid_signal(self) -> float:
        """LDPC Iteration Depth signal [0, 1]."""
        return self.last_iteration_count / max(self.max_iter, 1)

    @property
    def syndrome_signal(self) -> float:
        """Syndrome weight signal [0, 1]."""
        return self.syndrome_weight / max(len(self._H_rows), 1)

    @property
    def saturation_signal(self) -> float:
        """Saturation flag as float (0.0 or 1.0)."""
        return float(self.saturation_flag)
