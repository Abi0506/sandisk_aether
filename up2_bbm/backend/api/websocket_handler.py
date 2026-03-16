"""WebSocket handler for real-time dashboard streaming."""
from __future__ import annotations
import json
import asyncio
from fastapi import WebSocket, WebSocketDisconnect


async def simulation_websocket(websocket: WebSocket, sim_state: dict):
    await websocket.accept()
    sim_state['connected_clients'].append(websocket)
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            action = data.get('action', '')

            if action == 'start':
                sim_state['running'] = True
                sim_state['speed'] = data.get('speed', 1)
                # Start continuous simulation loop
                asyncio.create_task(
                    _run_continuous(websocket, sim_state)
                )
            elif action == 'stop':
                sim_state['running'] = False
            elif action == 'step':
                snapshot = _do_step(sim_state)
                await websocket.send_text(json.dumps(snapshot, default=str))
            elif action == 'reset':
                from ftl.ftl_simulator import FTLSimulator
                total_blocks = data.get('blocks', 256)
                sim_state['ftl'] = FTLSimulator(
                    total_blocks=total_blocks, seed=42
                )
                sim_state['ftl'].ml_engine = sim_state.get('ml_engine')
                sim_state['running'] = False
                snapshot = {
                    'step': 0,
                    'blocks': [b.to_dict() for b in sim_state['ftl'].physics.blocks],
                    'up2_stats': sim_state['ftl'].up2.get_stats(),
                    'baseline_stats': {
                        'bad_count': 0, 'memory_kb': total_blocks / 1024,
                        'p50_latency_ns': 50, 'p99_latency_ns': 55,
                        'erase_count': 0,
                    },
                    'new_events': [],
                    'predictive_catches': 0,
                    'ml_predictions': [],
                }
                await websocket.send_text(json.dumps(snapshot, default=str))
            elif action == 'set_speed':
                sim_state['speed'] = max(1, min(20, data.get('speed', 1)))
    except WebSocketDisconnect:
        if websocket in sim_state['connected_clients']:
            sim_state['connected_clients'].remove(websocket)
    except Exception:
        if websocket in sim_state['connected_clients']:
            sim_state['connected_clients'].remove(websocket)


async def _run_continuous(websocket: WebSocket, sim_state: dict):
    while sim_state.get('running', False):
        snapshot = _do_step(sim_state)
        try:
            await websocket.send_text(json.dumps(snapshot, default=str))
        except Exception:
            sim_state['running'] = False
            break
        speed = sim_state.get('speed', 1)
        await asyncio.sleep(1.0 / max(1, speed))


def _do_step(sim_state: dict) -> dict:
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'error': 'No simulator'}
    snapshot = ftl.step(n_ops=20)

    # Run ML predictions
    engine = sim_state.get('ml_engine')
    if engine is not None:
        try:
            preds = engine.batch_predict_all(ftl.physics.blocks, ftl.physics)
            snapshot['ml_predictions'] = preds[:20]
        except Exception:
            pass

    return snapshot
