"""FastAPI server entry point — AETHER + PRISM-FW Simulation Server."""
from __future__ import annotations
import sys, os, time
import asyncio
import importlib.util
import warnings
from typing import Optional
from fastapi import FastAPI, WebSocket, Request, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

# Ensure backend/ and project root are on the path for imports
_backend_dir = os.path.dirname(os.path.abspath(__file__))
_project_root = os.path.dirname(_backend_dir)
sys.path.insert(0, _backend_dir)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi.middleware.cors import CORSMiddleware
from prism_fw.core.memory_manager import GLOBAL_CACHE, get_config

from api.simulation_routes import router as sim_router
from api.ml_routes import router as ml_router
from api.websocket_handler import simulation_websocket
from prism_fw.api.prism_router import router as prism_router, set_sim_state
from prism_fw.api.ws_stream import prism_ws_stream

try:
    from sklearn.exceptions import InconsistentVersionWarning
    warnings.filterwarnings('ignore', category=InconsistentVersionWarning)
except Exception:
    pass

app = FastAPI(title="AETHER + PRISM-FW Simulation Server")

_static_dir = os.path.join(_backend_dir, 'static')
os.makedirs(_static_dir, exist_ok=True)
app.mount('/static', StaticFiles(directory=_static_dir), name='static')

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global simulation state
sim_state: dict = {
    'ftl': None,
    'ml_engine': None,
    'prism_engine': None,
    'running': False,
    'speed': 1,
    'connected_clients': [],
    'prism_clients': [],
}
_ml_bootstrap_started = False
_stats_top_risk_cache: list = []
_stats_top_risk_cache_ts: float = 0.0


def _get_run_full_ml_pipeline():
    """Load the local backend ML pipeline entrypoint safely.

    Avoids collisions with other top-level modules named `ml`.
    """
    ml_init = os.path.join(_backend_dir, 'ml', '__init__.py')
    spec = importlib.util.spec_from_file_location(
        'up2_backend_ml',
        ml_init,
        submodule_search_locations=[os.path.join(_backend_dir, 'ml')],
    )
    if spec is None or spec.loader is None:
        raise ImportError('Unable to load backend/ml/__init__.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['up2_backend_ml'] = module
    spec.loader.exec_module(module)
    run_pipeline = getattr(module, 'run_full_ml_pipeline', None)
    if run_pipeline is None:
        raise ImportError('run_full_ml_pipeline not found in backend/ml/__init__.py')
    return run_pipeline


def _ensure_ml_engine(force_retrain: bool = False):
    """Initialize ML engine on demand and attach it to the simulator."""
    if sim_state.get('ml_engine') is not None and not force_retrain:
        return sim_state['ml_engine'], {}
    run_full_ml_pipeline = _get_run_full_ml_pipeline()
    result = run_full_ml_pipeline(total_blocks=256, force_retrain=force_retrain)
    sim_state['ml_engine'] = result['engine']
    if sim_state.get('ftl') is not None:
        sim_state['ftl'].ml_engine = sim_state['ml_engine']
    return sim_state['ml_engine'], result


async def _bootstrap_ml_async():
    try:
        await asyncio.to_thread(_ensure_ml_engine, False)
        print('ML engine initialized in background.')
    except Exception as e:
        print(f"ML init skipped (models will train on first request): {e}")

fleet = None
physics_validator = None

app.include_router(sim_router)
app.include_router(ml_router)
app.include_router(prism_router)

# Rate-limiting security middleware
_RATE_LOG: dict[str, list[float]] = {}
DEMO_API_KEY = 'prism-fw-hackathon-2026'
RATE_LIMIT = 60  # max requests per second per IP


@app.middleware('http')
async def security_middleware(request: Request, call_next):
    ip = request.client.host if request.client else 'unknown'
    now = time.time()
    log = _RATE_LOG.setdefault(ip, [])
    _RATE_LOG[ip] = [t for t in log if now - t < 1.0]
    if len(_RATE_LOG[ip]) >= RATE_LIMIT:
        return JSONResponse(
            {'error': 'rate limit exceeded', 'limit': RATE_LIMIT},
            status_code=429,
        )
    _RATE_LOG[ip].append(now)
    response = await call_next(request)
    response.headers['X-PRISM-System'] = 'AETHER-v2'
    response.headers['X-Security'] = 'HMAC+AES128GCM+Merkle'
    return response


@app.on_event("startup")
async def startup():
    from ftl.ftl_simulator import FTLSimulator
    sim_state['ml_engine'] = None

    sim_state['ftl'] = FTLSimulator(total_blocks=256, seed=42)
    if sim_state['ml_engine'] is not None:
        sim_state['ftl'].ml_engine = sim_state['ml_engine']

    # Defer ML initialization until explicitly requested by endpoints.
    # Startup-time model loading can monopolize CPU/GIL and delay API responses.

    # Initialize PRISM-FW engine
    try:
        from prism_fw import PRISMEngine
        ftl = sim_state['ftl']
        prism = PRISMEngine(
            nand_sim=ftl.physics,
            bbm_tiers=ftl.up2,
            model_dir=os.path.join(_project_root, 'prism_fw', 'models'),
        )
        sim_state['prism_engine'] = prism
        print("PRISM-FW engine initialized.")
    except Exception as e:
        print(f"PRISM-FW init skipped: {e}")
        sim_state['prism_engine'] = None

    print("Server ready.")
    set_sim_state(sim_state)

    global fleet, physics_validator
    try:
        from prism_fw.fleet.fleet_simulator import FleetSimulator
        fleet = FleetSimulator()
    except Exception as e:
        print(f"Fleet simulator init skipped: {e}")
        fleet = None

    try:
        from prism_fw.validation.physics_validator import PhysicsValidator
        physics_validator = PhysicsValidator()
    except Exception as e:
        print(f"Physics validator init skipped: {e}")
        physics_validator = None


@app.websocket("/ws/simulation")
async def ws_simulation(websocket: WebSocket):
    await simulation_websocket(websocket, sim_state)


@app.websocket("/prism/ws/live-stream")
async def ws_prism(websocket: WebSocket):
    await prism_ws_stream(websocket, sim_state)


@app.get("/api/stats")
async def get_stats(include_predictions: bool = Query(default=False)):
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {}
    top_risk_blocks = []
    engine = sim_state.get('ml_engine')
    if include_predictions and engine is None:
        try:
            engine, _ = await asyncio.to_thread(_ensure_ml_engine, False)
        except Exception:
            engine = sim_state.get('ml_engine')
    global _stats_top_risk_cache, _stats_top_risk_cache_ts
    if include_predictions and engine is not None:
        try:
            now = time.time()
            if _stats_top_risk_cache and (now - _stats_top_risk_cache_ts) < 10.0:
                top_risk_blocks = list(_stats_top_risk_cache)
            else:
                preds = await asyncio.to_thread(engine.batch_predict_all, ftl.physics.blocks, ftl.physics)
                top_risk_blocks = preds[:10]
                _stats_top_risk_cache = list(top_risk_blocks)
                _stats_top_risk_cache_ts = now
        except Exception:
            top_risk_blocks = list(_stats_top_risk_cache)
    prism = sim_state.get('prism_engine')
    smbus_log = []
    if prism is not None and getattr(prism, 'herald', None) is not None and hasattr(prism.herald, 'smbus'):
        smbus_log = prism.herald.smbus.get_log(5)
    return {
        'up2_stats': ftl.up2.get_stats(),
        'baseline_memory_kb': ftl.baseline.memory_bytes / 1024,
        'total_blocks': ftl.total_blocks,
        'step': ftl.current_step,
        'feature_engineering': {
            'raw_signals': 15,
            'derived_features': 109,
            'method': 'Physics derivatives: rate_of_change + acceleration + rolling_stats',
            'competitor_comparison': '109 physics-informed vs competitor 150+ historical',
        },
        'memory': {
            'feature_cache_mb': round(GLOBAL_CACHE.usage_mb, 2),
            'cache_blocks': len(GLOBAL_CACHE._cache),
            'config_max_mb': get_config().max_feature_cache_mb,
            'using_float16': get_config().use_float16,
        },
        'oob_channels': ['BLE (AES-128-GCM)', 'UART', 'SMBus/I2C (BMC)'],
        'oob_channel_count': 3,
        'smbus_log': smbus_log,
        'top_risk_blocks': top_risk_blocks,
    }


@app.post("/api/simulate/run_steps")
async def run_steps(n: int = 50):
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {"error": "Simulator not initialized"}
    results = []
    for _ in range(n):
        snapshot = ftl.step(n_ops=20)
        results.append(snapshot)
    return {"steps": n, "final_snapshot": results[-1]}


@app.get("/api/ml/train")
async def trigger_training(force: bool = False):
    _, result = await asyncio.to_thread(_ensure_ml_engine, force)
    return {"status": "trained", "metrics": result.get('svm_metrics', {})}


@app.get("/api/ml/predict/{pba}")
async def predict_block_failure(pba: int):
    ftl = sim_state.get('ftl')
    engine = sim_state.get('ml_engine')
    if ftl is None:
        return {"error": "Not initialized"}
    if engine is None:
        try:
            engine, _ = await asyncio.to_thread(_ensure_ml_engine, False)
        except Exception as e:
            return {"error": f"ML unavailable: {e}"}
    block = ftl.physics.blocks[pba % len(ftl.physics.blocks)]
    pred = engine.predict_block(block, ftl.physics)
    return pred


@app.get("/api/ml/predict")
async def predict_block_failure_default(pba: int = Query(default=0, ge=0)):
    """Compatibility alias for clients expecting a non-parameterized predict path."""
    return await predict_block_failure(pba)


@app.post('/api/simulate/set-workload')
async def set_workload(workload: str):
    """Switch workload profile for hotspot simulation."""
    from ftl.ftl_simulator import FTLSimulator
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'error': 'Simulator not initialized'}
    if workload in FTLSimulator.WORKLOAD_PROFILES:
        ftl.current_workload = workload
        return {'status': 'ok', 'workload': workload,
                'profile': FTLSimulator.WORKLOAD_PROFILES[workload]}
    return {'error': f'Unknown workload: {workload}',
            'available': list(FTLSimulator.WORKLOAD_PROFILES.keys())}


@app.get('/api/security/status')
async def get_security_status():
    """Return security layer status."""
    ftl = sim_state.get('ftl')
    smt_stats = {}
    if ftl:
        up2 = ftl.up2
        smt_stats = up2.smt.get_stats() if hasattr(up2, 'smt') and up2.smt else {}
    return {
        'oob_encryption': 'AES-128-GCM',
        'bbt_signing': 'HMAC-SHA256 truncated 8B',
        'metadata_integrity': 'SHA-256 Merkle tree',
        'merkle_root': smt_stats.get('merkle_root', 'N/A'),
        'verified_entries': smt_stats.get('leaf_count', 0),
        'boot_verified': smt_stats.get('verified', False),
        'rate_limit_rps': RATE_LIMIT,
        'novelty': 'First SSD simulation with crypto BBT integrity',
    }


@app.get('/api/maintenance/schedule/{block_id}')
async def get_maintenance_schedule(block_id: int):
    prism = sim_state.get('prism_engine')
    if prism is None:
        return {'error': 'PRISM engine not initialized'}
    risk_data = prism.get_block_risk(block_id)
    windows = risk_data.get('maintenance_windows', [])
    return {
        'block_id': block_id,
        'optimal_replace_date': windows[1]['date'] if len(windows) > 1 else 'N/A',
        'days_remaining_est': windows[1]['days_from_now'] if len(windows) > 1 else 0,
        'windows': windows,
        'failure_pattern': risk_data.get('failure_pattern', {}),
        'ctf_point': risk_data.get('cycles_to_failure', 0),
    }


@app.get('/api/security/smart-trust-report')
async def smart_trust_report():
    prism = sim_state.get('prism_engine')
    if prism is None or not hasattr(prism, 'zt_validator'):
        return {'summary': {}, 'anomalies': []}
    return {
        'summary': prism.zt_validator.get_trust_summary(),
        'anomalies': prism.zt_validator.get_anomaly_log(20),
    }


@app.get('/api/fleet/status')
async def get_fleet_status():
    prism = sim_state.get('prism_engine')
    if prism is not None and hasattr(prism, 'get_fleet_status'):
        return prism.get_fleet_status()
    if fleet is None:
        return {'error': 'Fleet simulator not initialized'}
    return fleet.step()


@app.get('/fleet/status')
async def get_fleet_status_alias():
    return await get_fleet_status()


@app.get('/fleet/alerts')
async def get_fleet_alerts_alias():
    prism = sim_state.get('prism_engine')
    if prism is None or not hasattr(prism, 'get_fleet_alerts'):
        return {'error': 'Fleet intelligence not initialized'}
    return prism.get_fleet_alerts()


@app.get('/api/fleet/health')
async def get_fleet_health():
    prism = sim_state.get('prism_engine')
    if prism is None:
        return {'error': 'PRISM engine not initialized'}
    if hasattr(prism, 'get_fleet_health'):
        return prism.get_fleet_health()
    if hasattr(prism, 'fleet_learner'):
        return prism.fleet_learner.get_fleet_health()
    return {'error': 'Fleet learner not initialized'}


@app.get('/fleet/health')
async def get_fleet_health_alias():
    return await get_fleet_health()


@app.post('/fleet/demo')
async def run_fleet_demo(rounds: int = Query(default=12, ge=1, le=120)):
    prism = sim_state.get('prism_engine')
    if prism is None or not hasattr(prism, 'fleet_intelligence'):
        return {'error': 'Fleet intelligence not initialized'}
    return prism.fleet_intelligence.run_demo_simulation(rounds=rounds)


@app.get('/api/validation/physics-report')
async def get_physics_validation_report():
    if physics_validator is None:
        return {'error': 'Physics validator not initialized'}
    return physics_validator.generate_validation_report()


@app.get('/prism/security/bbt-integrity')
async def get_bbt_integrity():
    """Verify all BBT entries and return integrity status."""
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'status': 'not_initialized'}
    up2 = ftl.up2
    if not hasattr(up2, 'smt') or up2.smt is None:
        return {'status': 'not_configured'}
    results = up2.verify_all_entries()
    return {
        'merkle_root': up2.smt.root_hex,
        'leaf_count': up2.smt.get_stats()['leaf_count'],
        'verified_entries': results['verified'],
        'failed_entries': results['failed'],
        'failed_blocks': results['failed_blocks'],
        'overall_status': 'CLEAN' if results['failed'] == 0 else 'CORRUPT',
        'hmac_algorithm': 'HMAC-SHA256 truncated 8B',
        'tree_algorithm': 'SHA-256 Merkle binary tree',
    }


@app.get('/prism/prb/staging-queue')
async def get_prb_queue():
    """Get PRB staging queue status."""
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'prb_count': 0, 'queue': []}
    up2 = ftl.up2
    if not hasattr(up2, 'prb') or up2.prb is None:
        return {'prb_count': 0, 'queue': []}
    return {
        'prb_count': up2.prb.size,
        'migration_queue': up2.prb.get_migration_queue(10),
        'stats': up2.prb.get_stats(),
        'description': 'Blocks staged for lazy migration before failure',
    }


@app.get('/prism/xor-filter/stats')
async def get_xor_stats():
    """Get XOR filter stats vs CSBF comparison."""
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'available': False}
    up2 = ftl.up2
    if not hasattr(up2, 'xor_filter') or up2.xor_filter is None:
        return {'available': False}
    bpe = up2.xor_filter.bits_per_entry
    return {
        'available': up2.xor_filter._built,
        'memory_bytes': up2.xor_filter.memory_bytes,
        'bits_per_entry': round(bpe, 2),
        'csbf_bits_per_entry': 9.6,
        'memory_saving_pct': round(100 * (1 - bpe / 9.6), 1) if bpe > 0 else 0,
        'comparison': 'XOR filter vs Bloom filter for factory blocks',
    }


@app.post('/api/simulate/inject-fault')
async def inject_fault(zone: int = 0, intensity: float = 0.8):
    """Inject a thermal fault into a specific zone for demo."""
    prism = sim_state.get('prism_engine')
    if prism is not None:
        result = prism.inject_fault('thermal_spike',
                                   block_zone=zone, intensity=intensity)
        return result
    ftl = sim_state.get('ftl')
    if ftl is None:
        return {'error': 'Simulator not initialized'}
    # Direct injection without PRISM
    affected = []
    for block in ftl.physics.blocks:
        if block.zone_id == zone and not block.is_bad:
            block.pe_count = int(block.pe_count + block.pe_max * intensity * 0.1)
            block.ecc_errors_recent += int(20 * intensity)
            block.read_count += int(5000 * intensity)
            affected.append(block.pba)
    return {'fault': 'thermal_spike', 'zone': zone,
            'affected_blocks': len(affected)}


@app.get("/api/qm/policy-logic")
async def get_qm_policy():
    """Return QM-minimized AMPE policy Boolean expressions and C code."""
    prism = sim_state.get('prism_engine')
    if prism is not None and hasattr(prism, 'qm_results'):
        return {
            'tier_expressions': {
                str(k): v for k, v in prism.qm_results.items()
                if isinstance(k, int)
            },
            'total_stats': prism.qm_results.get('total', {}),
            'c_code': prism.qm_c_code,
            'description': 'QM-minimized AMPE Boolean decision logic',
        }
    # Fallback: compile on the fly
    try:
        from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler
        results = FirmwareLogicCompiler.compile()
        return {
            'tier_expressions': {
                str(k): v for k, v in results.items() if isinstance(k, int)
            },
            'total_stats': results.get('total', {}),
            'c_code': FirmwareLogicCompiler.to_c_code(results),
            'description': 'QM-minimized AMPE Boolean decision logic',
        }
    except Exception as e:
        return {'error': str(e)}

@app.get('/health')
async def health_check():
    return {'status': 'ok', 'service': 'AETHER + PRISM-FW'}
