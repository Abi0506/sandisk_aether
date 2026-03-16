"""PRISM-FW WebSocket live stream — pushes risk data at ~2 Hz."""
from __future__ import annotations
import asyncio
import json
from fastapi import WebSocket, WebSocketDisconnect


async def prism_ws_stream(websocket: WebSocket, sim_state: dict):
    """WebSocket handler that pushes PRISM risk snapshots at 2 Hz.

    Message format (JSON):
        {
            "type": "prism_snapshot",
            "step": int,
            "blocks": [{ "block_id": int, "R": float, "state": str }, ...],
            "health": { ... },
            "ampe_actions": [ ... ]
        }
    """
    await websocket.accept()
    prism_clients = sim_state.setdefault('prism_clients', [])
    prism_clients.append(websocket)

    try:
        while True:
            engine = sim_state.get('prism_engine')
            ftl = sim_state.get('ftl')

            if engine is not None and ftl is not None:
                # Progress NAND state so PRISM/LDPC/ML telemetry does not appear static while viewing dashboards.
                await asyncio.to_thread(ftl.step, n_ops=8)

                # Run one PRISM step on a sample of blocks
                block_count = len(ftl.physics.blocks)
                step_size = min(block_count, 64)
                step_offset = (engine._step_count * step_size) % block_count
                block_ids = list(range(step_offset, min(step_offset + step_size, block_count)))

                reports = await asyncio.to_thread(engine.step, block_ids)

                # Include every block's latest risk so the heatmap fills in fast
                all_risks_map = engine._last_risk_scores

                # Bad blocks (factory + runtime) — send as R = -1
                bad_ids = [
                    b.pba for b in ftl.physics.blocks if b.is_bad
                ]

                snapshot = {
                    'type': 'prism_snapshot',
                    'step': engine._step_count,
                    'blocks': [
                        {
                            'block_id': r.block_id,
                            'R': r.R,
                            'R_lo': r.R_lo,
                            'R_hi': r.R_hi,
                            'phase': r.phase,
                            'state': r.ampe_state,
                            'top_signal': r.top_signal,
                            'f_fused': r.f_fused,
                            'ldpc_rate_code': r.ldpc_rate_code,
                            's10_lid': r.s10_lid,
                            's10_syn': r.s10_syn,
                            's10_sat': r.s10_sat,
                            'ldpc_mode': r.ldpc_mode,
                            'ampe_tier_int': r.ampe_tier_int,
                            'failure_pattern': r.failure_pattern,
                            'maintenance_windows': r.maintenance_windows,
                            'feature_count': r.feature_count,
                            'trust': r.trust,
                            'shap_top3': r.shap_top3,
                            'explanation': r.explanation,
                            'cycles_to_failure': r.cycles_to_failure,
                            'ecc_mode': r.ecc_mode,
                            'ecc_stage': r.ecc_stage,
                        }
                        for r in reports
                    ],
                    # Full risk map — send all analysed blocks every tick
                    'all_risks': {str(k): round(v, 4) for k, v in all_risks_map.items()},
                    'bad_block_ids': bad_ids,
                    'health': engine.get_health_summary(),
                    'fleet': engine.get_fleet_health() if hasattr(engine, 'get_fleet_health') else {},
                    'ampe_actions': engine.policy_engine.get_action_log()[-5:],
                }

                try:
                    await websocket.send_text(json.dumps(snapshot, default=str))
                except Exception:
                    break

            await asyncio.sleep(0.5)  # 2 Hz

    except WebSocketDisconnect:
        pass
    finally:
        if websocket in prism_clients:
            prism_clients.remove(websocket)
