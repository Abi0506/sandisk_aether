"""TIER-5 Fleet Data Aggregator for cross-drive reliability analytics."""
from __future__ import annotations

from collections import deque
from statistics import mean


class FleetDataAggregator:
    """Collects and aggregates telemetry histories for multiple drives."""

    def __init__(self, history_len: int = 256):
        self._history_len = max(16, int(history_len))
        self.fleet_data: dict[int, deque] = {}

    def register_drive(self, drive_id: int) -> None:
        drive_id = int(drive_id)
        if drive_id not in self.fleet_data:
            self.fleet_data[drive_id] = deque(maxlen=self._history_len)

    def update_drive_telemetry(self, drive_id: int, telemetry: dict) -> None:
        drive_id = int(drive_id)
        self.register_drive(drive_id)
        self.fleet_data[drive_id].append(dict(telemetry or {}))

    def get_fleet_metrics(self) -> dict:
        per_drive = {}
        all_risks = []
        degraded = 0

        for drive_id, hist in self.fleet_data.items():
            if not hist:
                continue
            latest = hist[-1]
            risk = float(latest.get("failure_risk_score", 0.0))
            all_risks.append(risk)
            if risk >= 0.6:
                degraded += 1

            per_drive[drive_id] = {
                "samples": len(hist),
                "latest": latest,
                "rolling_risk_mean": round(mean(float(x.get("failure_risk_score", 0.0)) for x in hist), 4),
                "rolling_rber_mean": round(mean(float(x.get("RBER", 0.0)) for x in hist), 8),
                "rolling_ecc_mean": round(mean(float(x.get("ECC_corrections", 0.0)) for x in hist), 4),
                "rolling_latency_mean": round(mean(float(x.get("latency_deviation", 0.0)) for x in hist), 4),
            }

        fleet_risk_mean = round(mean(all_risks), 4) if all_risks else 0.0
        return {
            "drive_count": len(self.fleet_data),
            "degraded_drives": degraded,
            "fleet_risk_mean": fleet_risk_mean,
            "drives": per_drive,
        }
