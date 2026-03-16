"""PRISM-FW Integration Tests — 7 test suite covering all new modules."""
from __future__ import annotations
import os
import sys
import struct

import pytest
import numpy as np

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


# ---- TEST 1: OOB Packet Roundtrip ----

def test_oob_packet_roundtrip():
    from prism_fw.herald.ble_alert import pack_oob, crc16_ccitt

    pkt = pack_oob(
        pkt_type=0x02, seq=1, block_id=42,
        risk_float=0.83, tier=2, phase=1,
        pe=5000, top_sig=3, sig_wt_float=0.65,
        ctf=1200, ldpc_rate=1, temp=55,
        ber_float=1e-6, ci_float=0.15,
    )

    # Should be exactly 20 bytes
    assert len(pkt) == 20, f"Expected 20 bytes, got {len(pkt)}"

    # CRC should match
    crc_computed = crc16_ccitt(pkt[:18])
    crc_in_pkt = struct.unpack('>H', pkt[18:])[0]
    assert crc_computed == crc_in_pkt, f"CRC mismatch: {crc_computed} vs {crc_in_pkt}"

    # Risk byte check: 0.83 * 255 = 211.65 → 211
    assert pkt[4] == int(0.83 * 255), f"Risk byte: expected {int(0.83 * 255)}, got {pkt[4]}"


# ---- TEST 2: QM Compiles ----

def test_qm_compiles():
    from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler

    results = FirmwareLogicCompiler.compile()
    assert 'total' in results
    assert results['total']['after'] < results['total']['before']

    c_code = FirmwareLogicCompiler.to_c_code(results)
    assert 'ampe_tier_fw' in c_code
    assert 'return 0;' in c_code


# ---- TEST 3: LDPC Adaptive Rate ----

def test_ldpc_adaptive_rate():
    from prism_fw.slim_ldpc.decoder import SLIMLDPCDecoder

    dec = SLIMLDPCDecoder()
    dec.set_risk_tier(0)
    assert dec.k == 112, f"Tier 0: expected k=112, got {dec.k}"

    dec.set_risk_tier(2)
    assert dec.k == 104, f"Tier 2: expected k=104, got {dec.k}"

    dec.set_risk_tier(4)
    assert dec.k == 80, f"Tier 4: expected k=80, got {dec.k}"


# ---- TEST 4: LDPC Decode No Error ----

def test_ldpc_decode_no_error():
    from prism_fw.slim_ldpc.decoder import SLIMLDPCDecoder

    dec = SLIMLDPCDecoder()
    dec.set_risk_tier(0)

    # All-zeros is a valid codeword (syndrome = 0)
    received = np.zeros(dec.n, dtype=int)
    decoded, success = dec.decode(received)
    assert success is True, "All-zeros codeword should decode successfully"


# ---- TEST 5: TCN Push Returns None Before Window ----

def test_tcn_push_returns_none_before_window():
    from prism_fw.epe.tcn_predictor import TCNLitePredictor

    # No weights file — should not crash
    tcn = TCNLitePredictor('nonexistent_weights.npz')
    sig = np.random.rand(11)
    for i in range(31):
        result = tcn.push(0, sig)
        assert result is None, f"Push {i}: expected None before window full, got {result}"


# ---- TEST 6: HERALD Dual Channel ----

def test_herald_dual_channel():
    from prism_fw.herald.ble_alert import DualChannelTransmitter, pack_oob

    tx = DualChannelTransmitter(udp_port=15555)
    pkt = pack_oob(
        pkt_type=1, seq=0, block_id=42,
        risk_float=0.3, tier=1, phase=1,
        pe=100, top_sig=2, sig_wt_float=0.4,
        ctf=500, ldpc_rate=0, temp=35,
        ber_float=1e-6, ci_float=0.1,
    )
    # Should not raise
    tx.send(pkt)
    assert tx.alert_count >= 1


# ---- TEST 7: QM Tier Assignment Correctness ----

def test_qm_tier_assignment_correctness():
    from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler

    ones, dc = FirmwareLogicCompiler.build_truth_table()

    # R=3 (bits 1:0 = 11) should map to tier 4 (IMMEDIATE_RETIREMENT)
    # For R=3, beta=0, trend=3: combo = 0b110011 = 51
    # But beta=0 + R>1 is don't-care. Let's use beta=1, trend=0:
    # R=3, beta=1, trend=0: combo = R0|R1|B0|B1|T0|T1 = 1+2+4+0+0+0 = 7
    # Actually: R=3 means bits 0,1 are both 1. beta=1 means bit 2 is 1, bit 3 is 0.
    # trend=0: bits 4,5 = 0.
    # combo = (1<<0) | (1<<1) | (1<<2) = 7
    assert 7 in ones[4], f"R=3,beta=1,trend=0 (combo=7) should be tier 4, but not found in {ones[4]}"

    # R=0, beta=1, trend=0 → NORMAL (tier 0)
    # combo = (0<<0) | (0<<1) | (1<<2) | (0<<3) | (0<<4) | (0<<5) = 4
    assert 4 in ones[0], f"R=0,beta=1,trend=0 (combo=4) should be tier 0, but not found in {ones[0]}"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
