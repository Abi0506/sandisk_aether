"""Fleet-level failure risk prediction and wave detection."""
from __future__ import annotations

from statistics import mean


class FleetFailurePredictor:
    def compute_fleet_risk(self, fleet_metrics: dict, abnormal_drives: list[int]) -> float:
        drive_count = max(1, int(fleet_metrics.get("drive_count", 1)))
        degraded = int(fleet_metrics.get("degraded_drives", 0))
        avg_risk = float(fleet_metrics.get("fleet_risk_mean", 0.0))
        abnormal_ratio = len(abnormal_drives) / drive_count

        risk = (0.55 * avg_risk) + (0.25 * (degraded / drive_count)) + (0.20 * abnormal_ratio)
        return max(0.0, min(1.0, round(risk, 4)))

    def detect_degradation_wave(self, fleet_data: dict[int, list | tuple]) -> dict:
        rising = 0
        total = 0

        for _drive, hist in fleet_data.items():
            h = list(hist)
            if len(h) < 5:
                continue
            total += 1
            rber = [float(x.get("RBER", 0.0)) for x in h[-5:]]
            ecc = [float(x.get("ECC_corrections", 0.0)) for x in h[-5:]]
            lat = [float(x.get("latency_deviation", 0.0)) for x in h[-5:]]

            if self._is_rising(rber) and self._is_rising(ecc) and self._is_rising(lat):
                rising += 1

        ratio = rising / max(1, total)
        return {
            "wave_detected": ratio >= 0.3 and rising >= 2,
            "drives_in_wave": rising,
            "drive_count_evaluated": total,
            "wave_ratio": round(ratio, 4),
        }

    def predict_failure_spread(self, fleet_risk: float, wave: dict, abnormal_drives: list[int]) -> dict:
        wave_factor = float(wave.get("wave_ratio", 0.0))
        spread = min(1.0, fleet_risk * (1.0 + wave_factor * 0.9))
        horizon = 14 if spread >= 0.75 else (30 if spread >= 0.5 else 60)
        return {
            "failure_spread_score": round(spread, 4),
            "forecast_horizon_days": horizon,
            "at_risk_drive_count": len(abnormal_drives),
        }

    @staticmethod
    def _is_rising(values: list[float]) -> bool:
        if len(values) < 3:
            return False
        diffs = [values[i + 1] - values[i] for i in range(len(values) - 1)]
        return mean(diffs) > 0
