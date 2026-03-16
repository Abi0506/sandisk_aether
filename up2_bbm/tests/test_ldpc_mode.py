from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_ldpc_mode_transitions_follow_risk():
    from prism_fw.core.ldpc_controller import LDPCController

    ctrl = LDPCController()

    assert ctrl.set_mode_for_risk(block_id=1, risk=0.20) == 'aggressive'
    assert ctrl.mode_to_rate_code(ctrl.get_mode()) == 0

    assert ctrl.set_mode_for_risk(block_id=1, risk=0.50) == 'nominal'
    assert ctrl.mode_to_rate_code(ctrl.get_mode()) == 1

    assert ctrl.set_mode_for_risk(block_id=1, risk=0.70) == 'robust'
    assert ctrl.mode_to_rate_code(ctrl.get_mode()) == 3

    assert ctrl.set_mode_for_risk(block_id=1, risk=0.90) == 'ultra_robust'
    assert ctrl.mode_to_rate_code(ctrl.get_mode()) == 4

    hist = ctrl.get_history(limit=10)
    assert len(hist) >= 3
    assert hist[-1]['mode'] == 'ultra_robust'
