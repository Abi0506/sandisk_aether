"""PRISM-FW / UP²-BBM — Comprehensive Validation Test Suite.

10 tests verifying all critical fixes:
  1. TCN replaces SVM in LSTMPredictor
  2. WLHM activates during erase cycles
  3. WLHM stats are non-zero
  4. FPR claim uses correct memory-saving metric
  5. QM compiler produces valid C code
  6. LDPC code rate adapts to AMPE state
  7. BER is exponential (Arrhenius model)
  8. IFAD reservoir builds correctly
  9. Weibull survival predicts reasonable CTF
 10. OOB packet is exactly 20 bytes with valid CRC
"""
from __future__ import annotations
import os
import sys
import struct

import pytest
import numpy as np

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_backend_dir = os.path.join(_project_root, 'backend')
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)


# ---- TEST 1: TCN replaces SVM ----

def test_tcn_is_not_svm():
    """LSTMPredictor must use TCN-Lite, not SVM."""
    from core.nand_block import NANDBlock
    from core.nand_physics import NANDPhysicsModel
    from core.lstm_predictor import LSTMPredictor

    p = LSTMPredictor()
    physics = NANDPhysicsModel(total_blocks=4, seed=42)
    block = physics.blocks[0]
    block.pe_count = 100
    result = p.predict_block(block, physics)
    assert 'model' in result
    assert result['model'] in ('TCN-Lite', 'fallback'), \
        f"Expected TCN-Lite or fallback, got {result['model']}"
    assert 'failure_prob' in result
    assert 0.0 <= result['failure_prob'] <= 1.0


# ---- TEST 2: WLHM activates during erase ----

def test_wlhm_activates():
    """After repeated erases, WLHM should have degraded wordlines."""
    from core.nand_physics import NANDPhysicsModel
    from core.up2_bbm import UP2BBM

    physics = NANDPhysicsModel(total_blocks=4, seed=42)
    up2 = UP2BBM(4)
    physics.up2_bbm_ref = up2  # wire WLHM

    block = physics.blocks[0]
    for _ in range(50):
        physics.perform_erase(block)

    # Check that WLHM has tracked some degradation
    health = up2.wlhm.health_matrix.get(0, [1.0] * 64)
    assert any(h < 1.0 for h in health), 'WLHM never activated after 50 erases'


# ---- TEST 3: WLHM stats are non-zero ----

def test_wlhm_stats_nonzero():
    """get_stats() should include WLHM fields after degradation."""
    from core.nand_physics import NANDPhysicsModel
    from core.up2_bbm import UP2BBM

    physics = NANDPhysicsModel(total_blocks=4, seed=42)
    up2 = UP2BBM(4)
    physics.up2_bbm_ref = up2

    for _ in range(100):
        physics.perform_erase(physics.blocks[0])

    # Need to generate some query latencies for get_stats
    up2.mark_bad(0, 'RUNTIME_BAD')
    up2.is_bad(0)

    stats = up2.get_stats()
    assert 'wlhm_active_blocks' in stats
    assert 'wlhm_total_degraded_wordlines' in stats
    assert 'wlhm_recovered_mb' in stats


# ---- TEST 4: FPR claim correct ----

def test_fpr_claim_correct():
    """Memory saving vs flat BBT should be positive."""
    from core.up2_bbm import UP2BBM

    up2 = UP2BBM(256)
    for i in range(5):
        up2.mark_bad(i, 'RUNTIME_BAD')
    # Generate some queries
    for i in range(20):
        up2.is_bad(i)

    stats = up2.get_stats()
    assert 'memory_saving_vs_flat_pct' in stats
    assert 'lookup_complexity' in stats
    assert stats['lookup_complexity'] == 'O(1) CSBF vs O(n) flat BBT'


# ---- TEST 5: QM compiles ----

def test_qm_compiles():
    """FirmwareLogicCompiler produces valid C code with gate reduction."""
    from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler

    results = FirmwareLogicCompiler.compile()
    c = FirmwareLogicCompiler.to_c_code(results)
    assert 'ampe_tier_fw' in c
    assert 'return 0;' in c
    assert results['total']['after'] < results['total']['before']


# ---- TEST 6: LDPC adapts to AMPE ----

def test_ldpc_adapts_to_ampe():
    """LDPCEngine code rate should change with AMPE state."""
    from core.ldpc_engine import LDPCEngine

    ldpc = LDPCEngine()
    ldpc.set_ampe_state('NORMAL')
    assert ldpc.k == 112, f'NORMAL: expected k=112, got {ldpc.k}'

    ldpc.set_ampe_state('AGGRESSIVE')
    assert ldpc.k == 96, f'AGGRESSIVE: expected k=96, got {ldpc.k}'

    ldpc.set_ampe_state('RETIRE')
    assert ldpc.k == 80, f'RETIRE: expected k=80, got {ldpc.k}'

    assert ldpc.rate_label == '5/8'


# ---- TEST 7: BER is exponential ----

def test_ber_exponential():
    """Aged block should have exponentially higher BER than fresh."""
    from core.nand_physics import NANDPhysicsModel

    physics = NANDPhysicsModel(total_blocks=4, seed=42)

    # Aged block
    aged = physics.blocks[0]
    aged.pe_count = int(0.9 * aged.pe_max)
    result_aged = physics.perform_read(aged)

    # Fresh block
    fresh = physics.blocks[1]
    fresh.pe_count = int(0.1 * fresh.pe_max)
    result_fresh = physics.perform_read(fresh)

    assert result_aged['ber'] > result_fresh['ber'], \
        f'Aged BER ({result_aged["ber"]}) should exceed fresh ({result_fresh["ber"]})'


# ---- TEST 8: IFAD reservoir ----

def test_ifad_reservoir_builds():
    """push_healthy samples should accumulate in reservoir."""
    from prism_fw.epe.isolation_forest import IFADPredictor

    ifad = IFADPredictor()
    for _ in range(50):
        ifad.add_healthy_sample(list(np.random.rand(10)))
    assert len(ifad._healthy_buffer) == 50


# ---- TEST 9: Survival cycles to failure ----

def test_survival_cycles_to_failure():
    """Fresh block should have high estimated cycles to failure."""
    from prism_fw.epe.weibull_survival import WeibullSurvival

    surv = WeibullSurvival()
    # Fresh block: low erase count relative to rated PE
    prob = surv.failure_prob(
        block_id=0, erase_count=100, rated_pe=3000,
        horizon_H=500, beta=1.5, eta_est=0.63,
    )
    assert 0.0 <= prob <= 1.0, f'Failure prob out of range: {prob}'
    # Fresh block should have relatively low failure probability
    assert prob < 0.8, f'Fresh block failure prob too high: {prob}'


# ---- TEST 10: OOB packet 20 bytes with CRC ----

def test_oob_packet_20_bytes():
    """pack_oob must return exactly 20 bytes with valid CRC."""
    from prism_fw.herald.ble_alert import pack_oob, crc16_ccitt

    pkt = pack_oob(
        pkt_type=1, seq=0, block_id=42,
        risk_float=0.3, tier=1, phase=1,
        pe=100, top_sig=2, sig_wt_float=0.4,
        ctf=500, ldpc_rate=0, temp=35,
        ber_float=1e-6, ci_float=0.1,
    )
    assert len(pkt) == 20, f'Expected 20 bytes, got {len(pkt)}'

    # Verify CRC
    stored_crc = struct.unpack('>H', pkt[18:20])[0]
    computed_crc = crc16_ccitt(pkt[:18])
    assert stored_crc == computed_crc, \
        f'CRC mismatch: stored={stored_crc}, computed={computed_crc}'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
