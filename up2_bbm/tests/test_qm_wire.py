from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_qm_policy_payload_contains_canonical_fields():
    from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler

    results = FirmwareLogicCompiler.compile()

    assert 'c_snippet' in results
    assert 'truth_table' in results
    assert 'min_expr' in results
    assert results['gate_count_after'] < results['gate_count_before']
    assert 'ampe_tier_fw' in results['c_snippet']
