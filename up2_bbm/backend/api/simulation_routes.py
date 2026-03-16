"""Simulation REST endpoints."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


def get_sim_state():
    from main import sim_state
    return sim_state


@router.post("/run_steps")
async def run_steps(n: int = 50):
    state = get_sim_state()
    ftl = state.get('ftl')
    if ftl is None:
        return {"error": "Simulator not initialized"}
    results = []
    for _ in range(n):
        snapshot = ftl.step(n_ops=20)
        results.append(snapshot)
    return {"steps": n, "final_snapshot": results[-1]}


@router.post("/reset")
async def reset_simulation(total_blocks: int = 256, seed: int = 42):
    from ftl.ftl_simulator import FTLSimulator
    state = get_sim_state()
    state['ftl'] = FTLSimulator(total_blocks=total_blocks, seed=seed)
    state['ftl'].ml_engine = state.get('ml_engine')
    state['running'] = False
    return {"status": "reset", "total_blocks": total_blocks}


@router.get("/stats")
async def get_stats():
    state = get_sim_state()
    ftl = state.get('ftl')
    if ftl is None:
        return {}
    return {
        'up2_stats': ftl.up2.get_stats(),
        'baseline_memory_kb': ftl.baseline.memory_bytes / 1024,
        'total_blocks': ftl.total_blocks,
        'step': ftl.current_step,
    }
