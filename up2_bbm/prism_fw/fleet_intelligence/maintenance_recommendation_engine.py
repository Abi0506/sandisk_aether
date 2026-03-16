"""Fleet maintenance recommendation generation from risk intelligence."""
from __future__ import annotations


class MaintenanceRecommendationEngine:
    def prioritize_drives_for_maintenance(self, fleet_metrics: dict, abnormal_drives: list[int]) -> list[dict]:
        drives = fleet_metrics.get("drives", {})
        ranking = []
        for drive_id, data in drives.items():
            latest = data.get("latest", {})
            score = (
                0.50 * float(latest.get("failure_risk_score", 0.0))
                + 0.20 * float(latest.get("RBER", 0.0)) * 1000.0
                + 0.20 * float(latest.get("ECC_corrections", 0.0)) / 100.0
                + 0.10 * float(latest.get("latency_deviation", 0.0)) / 200.0
            )
            if int(drive_id) in abnormal_drives:
                score += 0.2
            ranking.append({"drive_id": int(drive_id), "priority_score": round(score, 4)})

        ranking.sort(key=lambda x: x["priority_score"], reverse=True)
        return ranking

    def generate_recommendations(self, fleet_risk: float, wave: dict, spread: dict, prioritized: list[dict]) -> dict:
        actions = []
        if fleet_risk > 0.7:
            actions.append("Schedule proactive replacement for top-priority drives")
            actions.append("Increase ECC strength fleet-wide for degraded cluster")
            actions.append("Redistribute write-heavy workloads from at-risk drives")
        elif fleet_risk > 0.45:
            actions.append("Apply firmware tuning for ECC and latency stabilization")
            actions.append("Advance SMART polling and diagnostics cadence")
        else:
            actions.append("Continue monitoring with standard maintenance cadence")

        if wave.get("wave_detected"):
            actions.append("Trigger fleet degradation wave incident review")

        top = prioritized[:5]
        return {
            "fleet_risk_score": fleet_risk,
            "recommended_actions": actions,
            "priority_drives": top,
            "spread_forecast": spread,
        }
