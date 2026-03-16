from __future__ import annotations

import os
import sys
import struct
import asyncio


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_oob_packet_contract_and_crc():
    from prism_fw.herald.ble_alert import pack_oob, crc16_ccitt

    pkt = pack_oob(
        pkt_type=0x02,
        seq=1,
        block_id=7,
        risk_float=0.8,
        tier=3,
        phase=2,
        pe=22000,
        top_sig=4,
        sig_wt_float=0.5,
        ctf=900,
        ldpc_rate=3,
        temp=44,
        ber_float=3e-5,
        ci_float=0.2,
    )
    assert len(pkt) == 20

    stored_crc = struct.unpack('>H', pkt[18:20])[0]
    computed_crc = crc16_ccitt(pkt[:18])
    assert stored_crc == computed_crc


def test_oob_format_schema_exposed():
    from prism_fw.api.prism_router import oob_format

    payload = asyncio.run(oob_format())
    fields = payload['fields']

    assert payload['packet_size_bytes'] == 20
    assert any(f['name'] == 'crc16_ccitt' for f in fields)
    assert any(f['name'] == 'ldpc_rate_code' for f in fields)
