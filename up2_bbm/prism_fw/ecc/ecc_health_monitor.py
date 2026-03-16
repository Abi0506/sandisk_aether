"""NAND telemetry fusion for ECC degradation scoring."""
from __future__ import annotations

from collections import deque


class ECCHealthMonitor:
    """Computes block-wise degradation signals from raw NAND telemetry."""

    def __init__(self, history_len: int = 32):
        self._history_len = max(8, int(history_len))
        self._lat_hist: dict[int, deque] = {}

    def assess(self, block_id: int, telemetry: dict) -> dict:
        rber = float(telemetry.get("rber", telemetry.get("raw_bit_error_rate", 0.0)))
        ecc_corr = float(telemetry.get("ecc_correction_count", telemetry.get("ecc_errors", 0.0)))
        ldpc_iter = float(telemetry.get("ldpc_iteration_count", telemetry.get("ldpc_iterations", 0.0)))
        pe = float(telemetry.get("pe_cycles", telemetry.get("program_erase_cycles", 0.0)))
        pe_max = max(1.0, float(telemetry.get("pe_max", telemetry.get("max_pe_cycles", 100000.0))))
        latency = float(telemetry.get("latency_ns", telemetry.get("latency_index", 0.0)))

        wear_ratio = max(0.0, min(1.0, pe / pe_max))
        rber_norm = max(0.0, min(1.0, rber * 1000.0))
        ecc_norm = max(0.0, min(1.0, ecc_corr / 120.0))
        ldpc_norm = max(0.0, min(1.0, ldpc_iter / 50.0))

        if block_id not in self._lat_hist:
            self._lat_hist[block_id] = deque(maxlen=self._history_len)
        self._lat_hist[block_id].append(latency)
        lat_trend = self._latency_trend(self._lat_hist[block_id])
        lat_trend_norm = max(0.0, min(1.0, lat_trend / max(latency, 1.0) * 12.0)) if latency > 0 else 0.0

        degradation_score = (
            0.30 * rber_norm
            + 0.22 * ecc_norm
            + 0.20 * ldpc_norm
            + 0.20 * wear_ratio
            + 0.08 * lat_trend_norm
        )

        return {
            "degradation_score": round(max(0.0, min(1.0, degradation_score)), 4),
            "latency_trend": float(lat_trend),
            "wear_ratio": round(wear_ratio, 4),
            "signals": {
                "rber_norm": round(rber_norm, 4),
                "ecc_norm": round(ecc_norm, 4),
                "ldpc_norm": round(ldpc_norm, 4),
                "latency_trend_norm": round(lat_trend_norm, 4),
            },
        }

    @staticmethod
    def _latency_trend(hist: deque) -> float:
        n = len(hist)
        if n < 3:
            return 0.0
        x_sum = n * (n - 1) / 2.0
        x2_sum = n * (n - 1) * (2 * n - 1) / 6.0
        y_sum = float(sum(hist))
        xy_sum = float(sum(i * v for i, v in enumerate(hist)))
        denom = n * x2_sum - x_sum * x_sum
        if abs(denom) < 1e-9:
            return 0.0
        return (n * xy_sum - x_sum * y_sum) / denom
