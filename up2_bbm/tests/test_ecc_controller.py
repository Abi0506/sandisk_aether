from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_predictive_ecc_mode_transitions():
    from prism_fw.ecc.predictive_ecc_controller import PredictiveECCController

    ctrl = PredictiveECCController()

    base = {
        "block_id": 7,
        "rber": 0.001,
        "ecc_correction_count": 0,
        "ldpc_iteration_count": 2,
        "pe_cycles": 100,
        "pe_max": 100000,
        "latency_ns": 1000,
        "degradation_trend": 0.0,
        "remaining_useful_life": 90000,
        "syndrome_clean": False,
    }

    e1 = ctrl.update_ecc_policy({**base, "failure_risk_score": 0.10})
    assert e1["mode"] == "LIGHT_ECC"

    e2 = ctrl.update_ecc_policy({**base, "failure_risk_score": 0.35})
    assert e2["mode"] == "STANDARD_LDPC"

    e3 = ctrl.update_ecc_policy({**base, "failure_risk_score": 0.62, "degradation_trend": 0.05})
    assert e3["mode"] in ("STRONG_LDPC", "SOFT_LDPC_RECOVERY")

    e4 = ctrl.update_ecc_policy({**base, "failure_risk_score": 0.88, "remaining_useful_life": 8000})
    assert e4["mode"] == "SOFT_LDPC_RECOVERY"
    assert ctrl.get_ecc_mode(7) == "SOFT_LDPC_RECOVERY"
