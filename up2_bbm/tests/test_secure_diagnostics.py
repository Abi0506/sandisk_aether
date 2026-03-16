from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_secret_sharing_roundtrip():
    from prism_fw.security.key_sharing_manager import KeySharingManager

    mgr = KeySharingManager()
    key = b"K" * 32
    shares = mgr.split_key(key, n_shares=5, threshold=3)
    restored = mgr.reconstruct_key(shares[:3], key_len=32)
    assert restored == key


def test_encryption_integrity_roundtrip():
    from prism_fw.diagnostics.oob_diagnostics import OOBDiagnostics

    diag = OOBDiagnostics(transmitter=None, n_shares=5, threshold=3)
    snap = diag.retrieve_diagnostic_snapshot(
        smart_metrics={"media_wear": 0.3},
        ecc_stats={"mode": "STANDARD_LDPC"},
        bbt_stats={"bad": 4},
        predictive_health={"risk": 0.41},
    )

    pkt = diag.send_health_report(snap)
    restored = diag.decrypt_report(pkt["payload_b64"])
    assert restored["smart_metrics"]["media_wear"] == 0.3
    assert restored["ecc_statistics"]["mode"] == "STANDARD_LDPC"
    assert restored["bad_block_table"]["bad"] == 4
