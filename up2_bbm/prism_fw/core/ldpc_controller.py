"""LDPC controller for AMPE closed-loop runtime mode transitions."""
from __future__ import annotations

import threading
import time


class LDPCController:
    MODE_CONFIG = {
        'ultra_robust': {'code_rate': 0.5, 'max_iter': 50, 'quant_bits': 6, 'minsum_offset': 0.25, 'rate_code': 4},
        'robust': {'code_rate': 0.67, 'max_iter': 30, 'quant_bits': 5, 'minsum_offset': 0.5, 'rate_code': 3},
        'nominal': {'code_rate': 0.8, 'max_iter': 10, 'quant_bits': 4, 'minsum_offset': 0.8, 'rate_code': 1},
        'aggressive': {'code_rate': 0.9, 'max_iter': 6, 'quant_bits': 3, 'minsum_offset': 1.0, 'rate_code': 0},
    }

    def __init__(self):
        self.mode = 'nominal'
        self._lock = threading.Lock()
        self._history: list[dict] = []
        self._latest_config = dict(self.MODE_CONFIG[self.mode])

    def _apply_config_for_mode(self, mode: str) -> None:
        self._latest_config = dict(self.MODE_CONFIG[mode])

    def set_mode(self, mode: str, block_id: int | None = None, reason: str = 'manual') -> str:
        if mode not in self.MODE_CONFIG:
            return self.mode
        with self._lock:
            if mode != self.mode:
                self.mode = mode
                self._apply_config_for_mode(mode)
                self._history.append({
                    'mode': mode,
                    'block_id': block_id,
                    'reason': reason,
                    'ts': time.time(),
                })
                if len(self._history) > 500:
                    self._history = self._history[-500:]
        return self.mode

    def set_mode_for_risk(self, block_id: int, risk: float) -> str:
        if risk > 0.85:
            return self.set_mode('ultra_robust', block_id=block_id, reason='risk_high')
        if risk > 0.65:
            return self.set_mode('robust', block_id=block_id, reason='risk_elevated')
        if risk > 0.40:
            return self.set_mode('nominal', block_id=block_id, reason='risk_medium')
        return self.set_mode('aggressive', block_id=block_id, reason='risk_low')

    def get_mode(self) -> str:
        with self._lock:
            return self.mode

    def get_config(self) -> dict:
        with self._lock:
            return dict(self._latest_config)

    def get_history(self, limit: int = 100) -> list[dict]:
        with self._lock:
            return list(self._history[-limit:])

    def mode_to_rate_code(self, mode: str) -> int:
        return int(self.MODE_CONFIG.get(mode, self.MODE_CONFIG['nominal'])['rate_code'])
