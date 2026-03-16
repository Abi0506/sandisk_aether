"""Predictive ECC adaptation controller for multi-stage decode selection."""
from __future__ import annotations

import time
from collections import defaultdict

from prism_fw.ecc.ecc_health_monitor import ECCHealthMonitor
from prism_fw.ecc.ecc_policy_engine import ECCPolicyEngine, ECCMode


class PredictiveECCController:
    """Prediction-driven ECC pipeline controller.

    Public APIs:
      - get_ecc_mode(block_id)
      - update_ecc_policy(telemetry)
    """

    STAGE_1 = "SYNDROME_CHECK"
    STAGE_2 = "BCH_HARD_LDPC"
    STAGE_3 = "SOFT_LDPC"
    STAGE_4 = "ML_ASSISTED_RECOVERY"

    def __init__(self):
        self._monitor = ECCHealthMonitor()
        self._policy = ECCPolicyEngine()
        self._mode_by_block: dict[int, ECCMode] = defaultdict(lambda: ECCMode.LIGHT_ECC)
        self._stage_by_block: dict[int, str] = defaultdict(lambda: self.STAGE_1)
        self._log: list[dict] = []

    def get_ecc_mode(self, block_id: int) -> str:
        return self._mode_by_block.get(int(block_id), ECCMode.LIGHT_ECC).value

    def get_pipeline_stage(self, block_id: int) -> str:
        return self._stage_by_block.get(int(block_id), self.STAGE_1)

    def update_ecc_policy(self, telemetry: dict) -> dict:
        block_id = int(telemetry.get("block_id", 0))

        health = self._monitor.assess(block_id, telemetry)
        risk = float(telemetry.get("failure_risk_score", telemetry.get("risk", 0.0)))
        trend = float(telemetry.get("degradation_trend", telemetry.get("trend", health.get("latency_trend", 0.0))))
        rul = float(telemetry.get("remaining_useful_life", telemetry.get("rul_cycles", 50000.0)))

        decision = self._policy.select_mode(
            risk=risk,
            degradation_score=float(health["degradation_score"]),
            trend=trend,
            rul_cycles=rul,
        )
        self._mode_by_block[block_id] = decision.mode

        syndrome_ok = bool(telemetry.get("syndrome_clean", False))
        stage = self._select_stage(decision.mode, syndrome_ok)
        self._stage_by_block[block_id] = stage

        rec = {
            "timestamp": time.time(),
            "block_id": block_id,
            "mode": decision.mode.value,
            "stage": stage,
            "risk": round(risk, 4),
            "degradation_score": health["degradation_score"],
            "trend": round(trend, 6),
            "rul_cycles": int(max(0.0, rul)),
            "rationale": decision.rationale,
        }
        self._log.append(rec)
        if len(self._log) > 800:
            self._log = self._log[-800:]
        return rec

    def get_status(self, limit: int = 200) -> dict:
        recent = self._log[-max(1, int(limit)):]
        mode_counts: dict[str, int] = {}
        for r in recent:
            mode_counts[r["mode"]] = mode_counts.get(r["mode"], 0) + 1
        return {
            "count": len(self._log),
            "mode_counts": mode_counts,
            "recent": recent,
        }

    def _select_stage(self, mode: ECCMode, syndrome_clean: bool) -> str:
        if syndrome_clean:
            return self.STAGE_1
        if mode in (ECCMode.LIGHT_ECC, ECCMode.STANDARD_LDPC):
            return self.STAGE_2
        if mode == ECCMode.STRONG_LDPC:
            return self.STAGE_3
        return self.STAGE_4
