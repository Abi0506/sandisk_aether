from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_fleet_intelligence_cycle_and_alerts():
    from prism_fw.fleet_intelligence.fleet_api import FleetIntelligenceAPI

    api = FleetIntelligenceAPI(expected_drives=10)

    for tick in range(8):
        for drive_id in range(10):
            api.ingest_block_telemetry(
                block_id=drive_id * 16 + tick,
                drive_id=drive_id,
                telemetry={
                    "RBER": 1e-4 + drive_id * 1e-5 + tick * 1e-6,
                    "ECC_corrections": 8 + drive_id + tick,
                    "block_retirement_rate": 0.02 if drive_id in (8, 9) else 0.0,
                    "latency_deviation": 10 + drive_id * 1.3 + tick,
                    "failure_risk_score": min(0.95, 0.12 + drive_id * 0.05 + tick * 0.03),
                },
            )

    status = api.run_cycle()
    alerts = api.get_alerts()
    health = api.get_health()

    assert status["fleet_metrics"]["drive_count"] == 10
    assert 0.0 <= status["fleet_risk"] <= 1.0
    assert "recommended_actions" in status["recommendations"]

    assert alerts["severity"] in {"low", "medium", "high", "critical"}
    assert isinstance(alerts["messages"], list)

    assert health["fleet_size"] == 10
    assert health["analytics_ready"] is True
