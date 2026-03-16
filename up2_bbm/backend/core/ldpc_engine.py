"""LDPC Engine — AMPE-driven adaptive code rate selection.

Wraps PRISM-FW SLIM LDPC codec with dynamic code rate switching
based on AMPE maintenance tier. Closes the AMPE→LDPC feedback loop.
"""
from __future__ import annotations

import os
import sys

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from prism_fw.slim_ldpc.decoder import SLIMLDPCCodec


class LDPCEngine:
    """Adaptive LDPC codec with AMPE-driven code rate selection."""

    RATE_MAP = {
        'NORMAL':     {'n': 128, 'k': 112, 'max_iter': 12, 'label': '7/8'},
        'ELEVATED':   {'n': 128, 'k': 112, 'max_iter': 12, 'label': '7/8'},
        'ACTIVE':     {'n': 128, 'k': 104, 'max_iter': 16, 'label': '13/16'},
        'AGGRESSIVE': {'n': 128, 'k': 96,  'max_iter': 20, 'label': '3/4'},
        'RETIRE':     {'n': 128, 'k': 80,  'max_iter': 24, 'label': '5/8'},
    }

    def __init__(self, mode: str = "normal", seed: int = 42):
        self.codec = SLIMLDPCCodec(mode=mode, seed=seed)
        self._ampe_state = 'NORMAL'
        self.n = 128
        self.k = 112
        self.max_iter = 12
        self.rate_label = '7/8'
        self.last_rate_change_step = 0

    def set_ampe_state(self, state: str, step: int = 0) -> None:
        """Switch LDPC code rate based on AMPE maintenance tier.

        Args:
            state: AMPE state string (NORMAL/ELEVATED/ACTIVE/AGGRESSIVE/RETIRE)
            step: Current simulation step for logging
        """
        if state == self._ampe_state:
            return
        cfg = self.RATE_MAP.get(state, self.RATE_MAP['NORMAL'])
        old_label = self.rate_label
        self._ampe_state = state
        self.n = cfg['n']
        self.k = cfg['k']
        self.max_iter = cfg['max_iter']
        self.rate_label = cfg['label']
        self.last_rate_change_step = step

        # Rebuild underlying codec for new rate
        if state in ('AGGRESSIVE', 'RETIRE'):
            self.codec = SLIMLDPCCodec(mode='high_risk')
        else:
            self.codec = SLIMLDPCCodec(mode='normal')
        self.codec.max_iterations = self.max_iter

        print(f'[LDPC] Code rate: {old_label} -> {self.rate_label} '
              f'(AMPE={state}, step={step})')

    def encode(self, data_bits: bytes) -> bytes:
        return self.codec.encode(data_bits)

    def decode(self, channel_llr: list[int]) -> tuple[bool, bytes, int, int]:
        return self.codec.decode(channel_llr)

    def get_iteration_depth(self) -> float:
        return self.codec.get_last_iteration_depth()

    def get_syndrome_weight(self) -> int:
        return self.codec.get_last_syndrome_weight()
