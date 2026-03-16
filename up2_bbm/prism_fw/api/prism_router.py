"""PRISM-FW API Router — REST endpoints for the PRISM dashboard."""
from __future__ import annotations
import os, sys
import base64

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

router = APIRouter(prefix="/prism", tags=["prism-fw"])

# Shared reference set from main.py at startup
_sim_state: dict | None = None


def set_sim_state(state: dict) -> None:
    """Called from main.py to inject the sim_state reference."""
    global _sim_state
    _sim_state = state


def _get_engine():
    """Get the PRISMEngine from the global sim_state."""
    if _sim_state is None:
        raise HTTPException(status_code=503, detail="PRISM router not configured")
    engine = _sim_state.get('prism_engine')
    if engine is None:
        raise HTTPException(status_code=503, detail="PRISM engine not initialized")
    return engine


# ---------- Models ----------
class FaultInjectionRequest(BaseModel):
    fault_type: str
    block_zone: int = 0
    block_id: int = 0
    intensity: float = 0.8
    multiplier: int = 5


class UARTTestRequest(BaseModel):
    block_id: int = 0
    payload_base64: str | None = None


# ---------- Endpoints ----------
@router.get("/health")
async def prism_health():
    engine = _get_engine()
    return engine.get_health_summary()


@router.get("/blocks/{block_id}/risk")
async def block_risk(block_id: int):
    engine = _get_engine()
    return engine.get_block_risk(block_id)


@router.get("/blocks/risk")
async def block_risk_default(block_id: int = Query(default=0, ge=0)):
    """Compatibility alias for clients expecting block risk without a path parameter."""
    return await block_risk(block_id)


@router.get("/blocks/all-risks")
async def all_risks():
    engine = _get_engine()
    return engine.get_all_risks()


@router.get("/blocks/{block_id}/signals")
async def block_signals(block_id: int):
    engine = _get_engine()
    raw = engine.signal_collector.collect(block_id)
    norm = engine.normalizer.normalize(raw)
    contributions = engine.fusion_engine.get_contributions(block_id)
    return {
        'block_id': block_id,
        'raw': raw,
        'normalized': norm,
        'contributions': contributions,
    }


@router.get("/blocks/{block_id}/history")
async def block_history(block_id: int, n: int = Query(default=100, le=500)):
    engine = _get_engine()
    return engine.get_block_history(block_id, n)


@router.get("/smart")
async def smart_attributes():
    engine = _get_engine()
    smart = engine.smart_collector.get_standard_smart()
    nvme_hex = engine.smart_collector.get_nvme_log_page_0xC0().hex()
    return {'smart': smart, 'nvme_0xC0_hex': nvme_hex}


@router.get("/ampe/actions")
async def ampe_actions(limit: int = Query(default=50, le=200)):
    engine = _get_engine()
    log = engine.policy_engine.get_action_log()
    return log[-limit:]


@router.get("/herald/alerts")
async def herald_alerts():
    engine = _get_engine()
    if engine.herald is None:
        return {'alerts': [], 'count': 0}
    return {
        'count': engine.herald._alert_count,
        'enabled': True,
    }


@router.post("/simulate/inject-fault")
async def inject_fault(req: FaultInjectionRequest):
    engine = _get_engine()
    result = engine.inject_fault(
        req.fault_type,
        block_zone=req.block_zone,
        block_id=req.block_id,
        intensity=req.intensity,
        multiplier=req.multiplier,
    )
    return result


@router.get("/lmcore/policy-logic")
async def get_policy_logic():
    engine = _get_engine()
    cache = getattr(engine, 'policy_logic_cache', None)
    if cache:
        if 'c_code' not in cache and 'c_snippet' in cache:
            cache['c_code'] = cache.get('c_snippet')
        return cache
    return {
        'truth_table': [],
        'min_expr': '0',
        'gate_count_before': 0,
        'gate_count_after': 0,
        'c_snippet': getattr(engine, 'qm_c_code', '/* unavailable */'),
        'c_code': getattr(engine, 'qm_c_code', '/* unavailable */'),
        'tiers': getattr(engine, 'qm_results', {}),
    }


@router.get('/ldpc/status')
async def get_ldpc_status(limit: int = Query(default=100, le=500)):
    engine = _get_engine()
    ctrl = getattr(engine, 'ldpc_controller', None)
    if ctrl is None:
        raise HTTPException(status_code=503, detail='LDPC controller not initialized')
    return {
        'mode': ctrl.get_mode(),
        'config': ctrl.get_config(),
        'history': ctrl.get_history(limit=limit),
    }


@router.post('/herald/uart-test')
async def uart_test(req: UARTTestRequest):
    from prism_fw.herald.ble_alert import pack_oob

    engine = _get_engine()
    herald = getattr(engine, 'herald', None)
    if herald is None:
        raise HTTPException(status_code=503, detail='HERALD transmitter not initialized')

    if req.payload_base64:
        payload = base64.b64decode(req.payload_base64)
    else:
        payload = pack_oob(
            pkt_type=0x02,
            seq=0,
            block_id=req.block_id,
            risk_float=0.92,
            tier=3,
            phase=2,
            pe=45000,
            top_sig=1,
            sig_wt_float=0.65,
            ctf=1200,
            ldpc_rate=3,
            temp=52,
            ber_float=2.0e-5,
            ci_float=0.12,
        )

    herald.send(payload, block_id=req.block_id, ampe_state='AGGRESSIVE', pattern_name='UART_TEST')
    return {
        'status': 'sent',
        'bytes': len(payload),
        'uart_device': getattr(herald, 'uart_port', None),
        'channels': ['UART', 'BLE/UDP'],
    }


@router.get('/herald/oob-format')
async def oob_format():
    return {
        'packet_size_bytes': 20,
        'byte_order': 'big-endian',
        'fields': [
            {'name': 'pkt_type', 'bytes': [0]},
            {'name': 'seq', 'bytes': [1]},
            {'name': 'block_id', 'bytes': [2, 3]},
            {'name': 'risk_u8', 'bytes': [4]},
            {'name': 'tier', 'bytes': [5]},
            {'name': 'phase', 'bytes': [6]},
            {'name': 'pe_cycles', 'bytes': [7, 8]},
            {'name': 'top_signal', 'bytes': [9]},
            {'name': 'signal_weight_u8', 'bytes': [10]},
            {'name': 'ctf_u16', 'bytes': [11, 12]},
            {'name': 'ldpc_rate_code', 'bytes': [13]},
            {'name': 'temperature_c', 'bytes': [14]},
            {'name': 'ber_u8', 'bytes': [15]},
            {'name': 'ci_u16', 'bytes': [16, 17]},
            {'name': 'crc16_ccitt', 'bytes': [18, 19]},
        ],
        'auth': 'AES-128-GCM available on UART/BLE channel',
    }


@router.get('/workload/status')
async def workload_status(limit: int = Query(default=50, le=500)):
    engine = _get_engine()
    return engine.get_workload_status(limit=limit)


@router.get('/patterns/library')
async def patterns_library(limit: int = Query(default=200, le=1000)):
    engine = _get_engine()
    return engine.get_failure_pattern_library(limit=limit)


@router.get('/security/smart-validation')
async def smart_validation(limit: int = Query(default=100, le=500)):
    engine = _get_engine()
    return engine.get_smart_validation_status(limit=limit)


@router.get('/maintenance/window')
async def maintenance_window(horizon_hours: int = Query(default=24, ge=1, le=168)):
    engine = _get_engine()
    return engine.get_maintenance_window(horizon_hours=horizon_hours)


@router.get('/ecc/status')
async def ecc_status(limit: int = Query(default=200, le=1000)):
    engine = _get_engine()
    return engine.get_ecc_status(limit=limit)


@router.get('/security/diagnostics')
async def security_diagnostics():
    engine = _get_engine()
    return engine.get_security_diagnostics_status()


@router.get('/logic/optimization')
async def logic_optimization():
    engine = _get_engine()
    return engine.get_logic_optimization_status()


@router.get('/fleet/status')
async def fleet_status():
    engine = _get_engine()
    return engine.get_fleet_status()


@router.get('/fleet/alerts')
async def fleet_alerts():
    engine = _get_engine()
    return engine.get_fleet_alerts()


@router.get('/fleet/health')
async def fleet_health():
    engine = _get_engine()
    return engine.get_fleet_health()
