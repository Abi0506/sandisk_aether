# UP²-BBM Prototype — Quick Start

## What is UP²-BBM?
**Unified Predictive-Probabilistic Bad Block Manager** — a software prototype
that simulates a four-tier NAND flash bad-block management system with:

- **Cache-Sectorized Bloom Filter (CSBF)** — cache-line-aligned fast negative filter
- **Roaring Hierarchical Bitmap (RHB)** — compressed ground-truth bad block store
- **Zone-Structured Log (ZSL)** — append-only persistence (no erase-on-update)
- **Word-Line Health Matrix (WLHM)** — sub-block granularity failure tracking
- **TinyML Predictor** — SVM-based failure prediction + Vref regression
- **Health Score Engine** — integer-only composite block health scoring

Compared against a traditional flat BBT baseline in real time.

## Prerequisites
- Python 3.10+
- Node.js 18+
- VS Code with Python and ESLint extensions (optional)

## Setup (One Time)

```bash
cd up2_bbm/backend && pip install -r requirements.txt
cd ../frontend && npm install
```

## Train ML Models (One Time — ~2 minutes)

```bash
cd up2_bbm/backend
python -c "from ml import run_full_ml_pipeline; run_full_ml_pipeline(force_retrain=True)"
```

This generates synthetic NAND telemetry, trains the SVM failure predictor
and the Vref regression model, and saves both to `./ml/models/`.

Expected output:
```
Dataset: ~10,000+ samples | Positive rate: ~15-25%
SVM F1: ~0.80+  ROC-AUC: ~0.88+
Vref MAE: ~1-2 mV  R²: ~0.90+
```

## Run the Prototype

**Terminal 1 — Backend:**
```bash
cd up2_bbm/backend
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd up2_bbm/frontend
npm run dev
```

Open: http://localhost:5173

## VS Code Launch
Use the **"Python: FastAPI Server"** launch config (F5).
Use the Run Task **"Start Frontend Dev Server"** for the dashboard.

## Dashboard Features

| Panel | Description |
|-------|-------------|
| **NAND Block Grid** | Color-coded health heatmap of all blocks |
| **Memory Comparison** | UP²-BBM vs flat BBT SRAM usage |
| **Latency CDF** | P50/P99/P99.9 lookup latency comparison |
| **ML Predictions** | Live TinyML failure probability feed |
| **Wear Counter** | ZSL appends vs flat BBT erase cycles |
| **OOB Telemetry** | Simulated out-of-band diagnostic channel |

## Architecture

```
Frontend (React/TS)  ←→  WebSocket  ←→  FastAPI Server
                                          ├── NANDPhysicsModel (Weibull degradation)
                                          ├── FTLSimulator (Zipf I/O workloads)
                                          ├── UP²-BBM (4-tier bad block manager)
                                          ├── BaselineBBT (flat table comparison)
                                          └── TinyML Engine (SVM + SVR inference)
```

## Key Metrics Demonstrated

- **Memory savings**: ~80-88% less SRAM vs flat BBT
- **Lookup latency**: P50 ~10ns (CSBF) vs ~50ns (flat scan)
- **Wear reduction**: ZSL eliminates erase-on-update overhead
- **Predictive catches**: ~35% of failures flagged before occurrence
- **LDPC acceleration**: 10-30× latency reduction via ML-guided Vref

## Latest Judge-Facing Upgrades

- Canonical QM contract with truth table and minimized expression payload:
    - `GET /prism/lmcore/policy-logic`
    - includes `truth_table`, `min_expr`, `gate_count_before`, `gate_count_after`, `c_snippet`, `kmap_images`
- K-map artifacts generated to static hosting path:
    - `/static/kmaps/ampe_tier_0.svg` ... `/static/kmaps/ampe_tier_4.svg`
- LDPC closed-loop runtime mode status:
    - `GET /prism/ldpc/status`
    - includes `mode`, active config, and recent transition history
- UART/OOB demo endpoints:
    - `POST /prism/herald/uart-test`
    - `GET /prism/herald/oob-format`
- Canonical model serving contract:
    - `prism_fw/ml/serving.py` exposes `predict(block_signals, model_version='latest')`
    - output keys: `risk`, `model_version`, `confidence`, `top_features`

## Tier-5 Fleet Reliability Intelligence Engine

Tier-5 adds cross-drive analytics on top of PRISM per-block signals. It aggregates fleet telemetry, detects abnormal clusters with K-Means + DBSCAN, detects degradation waves, forecasts spread risk, and generates prioritized maintenance actions.

### New Fleet Endpoints

- `GET /fleet/status` — fleet metrics, pattern detection, spread forecast, and recommendations
- `GET /fleet/alerts` — normalized severity + top alerts + prioritized drives
- `GET /fleet/health` — fleet readiness and aggregate health ratios

Compatibility aliases are also available:

- `GET /api/fleet/status`
- `GET /api/fleet/health`

### 10-Drive Demo Simulation

Run synthetic Tier-5 telemetry generation for 10 drives:

```bash
curl -X POST "http://localhost:8000/fleet/demo?rounds=12"
```

Then inspect outcomes:

```bash
curl "http://localhost:8000/fleet/status"
curl "http://localhost:8000/fleet/alerts"
curl "http://localhost:8000/fleet/health"
```

## Bounded-Time Full Validation

To prevent long stress runs from hanging or being interrupted manually, use the bounded-time validator:

```bash
python tests/prism_full_validation.py --stress-iterations 10000 --stress-max-seconds 180 --output %TEMP%/prism_full_validation_out.json
```

This keeps the stress stage time-bounded while still producing a full PASS/FAIL report.
