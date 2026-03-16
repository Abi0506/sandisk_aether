"""Fleet intelligence orchestration for status, health, and alert endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from prism_fw.fleet_intelligence.fleet_data_aggregator import FleetDataAggregator
from prism_fw.fleet_intelligence.fleet_failure_predictor import FleetFailurePredictor
from prism_fw.fleet_intelligence.fleet_pattern_analyzer import FleetPatternAnalyzer
from prism_fw.fleet_intelligence.maintenance_recommendation_engine import (
    MaintenanceRecommendationEngine,
)


class FleetIntelligenceAPI:
    """Runs Tier-5 fleet analytics from per-drive telemetry histories."""

    def __init__(self, expected_drives: int = 10, history_len: int = 256):
        self.expected_drives = max(1, int(expected_drives))
        self.aggregator = FleetDataAggregator(history_len=history_len)
        self.analyzer = FleetPatternAnalyzer()
        self.predictor = FleetFailurePredictor()
        self.recommender = MaintenanceRecommendationEngine()

        self._last_status: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fleet_metrics": {
                "drive_count": 0,
                "degraded_drives": 0,
                "fleet_risk_mean": 0.0,
                "drives": {},
            },
            "patterns": {"anomaly_detected": False, "abnormal_drives": [], "clusters": {}},
            "wave": {"wave_detected": False, "drives_in_wave": 0, "drive_count_evaluated": 0, "wave_ratio": 0.0},
            "spread": {"failure_spread_score": 0.0, "forecast_horizon_days": 60, "at_risk_drive_count": 0},
            "fleet_risk": 0.0,
            "recommendations": {
                "fleet_risk_score": 0.0,
                "recommended_actions": ["Continue monitoring with standard maintenance cadence"],
                "priority_drives": [],
                "spread_forecast": {"failure_spread_score": 0.0, "forecast_horizon_days": 60, "at_risk_drive_count": 0},
            },
        }

    def ingest_block_telemetry(self, block_id: int, drive_id: int, telemetry: dict) -> None:
        payload = dict(telemetry or {})
        payload["block_id"] = int(block_id)
        self.aggregator.update_drive_telemetry(drive_id, payload)

    def run_cycle(self) -> dict:
        fleet_metrics = self.aggregator.get_fleet_metrics()
        features = self.analyzer.extract_features(self.aggregator.fleet_data)
        X = features.get("X")

        kmeans = self.analyzer.run_kmeans_clustering(X, n_clusters=min(3, max(2, fleet_metrics.get("drive_count", 0))))
        dbscan = self.analyzer.run_dbscan_detection(X)
        patterns = self.analyzer.detect_abnormal_clusters(features, kmeans, dbscan)

        abnormal_drives = patterns.get("abnormal_drives", [])
        fleet_risk = self.predictor.compute_fleet_risk(fleet_metrics, abnormal_drives)
        wave = self.predictor.detect_degradation_wave(self.aggregator.fleet_data)
        spread = self.predictor.predict_failure_spread(fleet_risk, wave, abnormal_drives)

        ranked = self.recommender.prioritize_drives_for_maintenance(fleet_metrics, abnormal_drives)
        recs = self.recommender.generate_recommendations(fleet_risk, wave, spread, ranked)

        self._last_status = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fleet_metrics": fleet_metrics,
            "patterns": patterns,
            "wave": wave,
            "spread": spread,
            "fleet_risk": fleet_risk,
            "recommendations": recs,
        }
        return self.get_status()

    def get_status(self) -> dict:
        status = dict(self._last_status)
        status["fleet_size_target"] = self.expected_drives
        return status

    def get_alerts(self) -> dict:
        status = self.get_status()
        recs = status.get("recommendations", {})
        patterns = status.get("patterns", {})
        wave = status.get("wave", {})

        severity = "low"
        risk = float(status.get("fleet_risk", 0.0))
        if risk >= 0.75:
            severity = "critical"
        elif risk >= 0.5:
            severity = "high"
        elif risk >= 0.3:
            severity = "medium"

        messages = []
        if patterns.get("anomaly_detected"):
            messages.append("Abnormal fleet cluster detected")
        if wave.get("wave_detected"):
            messages.append("Degradation wave detected across fleet")
        messages.extend(recs.get("recommended_actions", [])[:3])

        return {
            "severity": severity,
            "fleet_risk": risk,
            "at_risk_drive_count": status.get("spread", {}).get("at_risk_drive_count", 0),
            "messages": messages,
            "priority_drives": recs.get("priority_drives", []),
        }

    def get_health(self) -> dict:
        status = self.get_status()
        metrics = status.get("fleet_metrics", {})
        drive_count = int(metrics.get("drive_count", 0))
        degraded = int(metrics.get("degraded_drives", 0))
        ready = drive_count >= min(3, self.expected_drives)

        return {
            "status": "ok" if ready else "warming_up",
            "fleet_size": drive_count,
            "degraded_drives": degraded,
            "healthy_ratio": round((drive_count - degraded) / max(1, drive_count), 4),
            "fleet_risk_mean": float(metrics.get("fleet_risk_mean", 0.0)),
            "analytics_ready": ready,
        }

    def run_demo_simulation(self, rounds: int = 12) -> dict:
        """Generate deterministic 10-drive synthetic telemetry to demo Tier-5 behavior."""
        rounds = max(1, int(rounds))
        for tick in range(rounds):
            for drive_id in range(self.expected_drives):
                telemetry = {
                    "RBER": 1e-4 + (drive_id * 5e-6) + (tick * 2e-6),
                    "ECC_corrections": 12 + drive_id * 2 + tick,
                    "block_retirement_rate": 0.01 + (drive_id % 3) * 0.005 + tick * 0.0008,
                    "latency_deviation": 8 + drive_id * 1.2 + tick * 0.4,
                    "failure_risk_score": min(0.95, 0.08 + drive_id * 0.035 + tick * 0.025),
                }
                self.aggregator.update_drive_telemetry(drive_id, telemetry)
        return self.run_cycle()
