"""Prediction-driven ECC policy selection for AETHER/PRISM firmware."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ECCMode(str, Enum):
    LIGHT_ECC = "LIGHT_ECC"
    STANDARD_LDPC = "STANDARD_LDPC"
    STRONG_LDPC = "STRONG_LDPC"
    SOFT_LDPC_RECOVERY = "SOFT_LDPC_RECOVERY"


@dataclass
class ECCDecision:
    mode: ECCMode
    risk: float
    degradation_score: float
    trend: float
    rul_cycles: float
    rationale: str


class ECCPolicyEngine:
    """Maps reliability predictions to adaptive ECC operating modes."""

    def select_mode(self, risk: float, degradation_score: float, trend: float, rul_cycles: float) -> ECCDecision:
        risk = max(0.0, min(1.0, float(risk)))
        degradation_score = max(0.0, min(1.0, float(degradation_score)))
        trend = float(trend)
        rul_cycles = max(0.0, float(rul_cycles))

        effective_risk = risk
        if trend > 0.03:
            effective_risk = min(1.0, effective_risk + 0.08)
        if rul_cycles < 20_000:
            effective_risk = min(1.0, effective_risk + 0.07)
        if degradation_score > 0.75:
            effective_risk = min(1.0, effective_risk + 0.06)

        if effective_risk < 0.2:
            mode = ECCMode.LIGHT_ECC
        elif effective_risk < 0.5:
            mode = ECCMode.STANDARD_LDPC
        elif effective_risk < 0.75:
            mode = ECCMode.STRONG_LDPC
        else:
            mode = ECCMode.SOFT_LDPC_RECOVERY

        return ECCDecision(
            mode=mode,
            risk=risk,
            degradation_score=degradation_score,
            trend=trend,
            rul_cycles=rul_cycles,
            rationale=(
                f"effective_risk={effective_risk:.3f}, trend={trend:.4f}, "
                f"rul={rul_cycles:.0f}, degr={degradation_score:.3f}"
            ),
        )
