"""ML REST endpoints."""
from __future__ import annotations
import asyncio
from fastapi import APIRouter

router = APIRouter(prefix="/api/ml", tags=["ml"])


def get_sim_state():
    from main import sim_state
    return sim_state


@router.get("/train")
async def trigger_training(force: bool = False):
    state = get_sim_state()
    from main import _ensure_ml_engine
    _, result = await asyncio.to_thread(_ensure_ml_engine, force)
    return {"status": "trained", "metrics": result.get('svm_metrics', {})}


@router.get("/predict/{pba}")
async def predict_block_failure(pba: int):
    state = get_sim_state()
    ftl = state.get('ftl')
    engine = state.get('ml_engine')
    if ftl is None:
        return {"error": "Not initialized"}
    if engine is None:
        try:
            from main import _ensure_ml_engine
            engine, _ = await asyncio.to_thread(_ensure_ml_engine, False)
        except Exception as e:
            return {"error": f"ML unavailable: {e}"}
    block = ftl.physics.blocks[pba % len(ftl.physics.blocks)]
    pred = engine.predict_block(block, ftl.physics)
    return pred


@router.get("/predictions")
async def get_all_predictions():
    state = get_sim_state()
    ftl = state.get('ftl')
    engine = state.get('ml_engine')
    if ftl is None:
        return {"error": "Not initialized"}
    if engine is None:
        try:
            from main import _ensure_ml_engine
            engine, _ = await asyncio.to_thread(_ensure_ml_engine, False)
        except Exception as e:
            return {"error": f"ML unavailable: {e}"}
    preds = engine.batch_predict_all(ftl.physics.blocks, ftl.physics)
    return {"predictions": preds[:50]}
