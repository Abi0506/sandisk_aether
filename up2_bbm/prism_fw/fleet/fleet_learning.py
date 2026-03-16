from collections import defaultdict

import numpy as np


class FleetLearningEngine:
    """
    Cross-drive pattern propagation for fleet-style learning.
    """

    PROPAGATION_FACTOR = 0.15
    SIMILARITY_THRESHOLD = 0.7
    MAX_PROPAGATION_HOPS = 2

    def __init__(self, n_drives: int = 10):
        self.n_drives = n_drives
        self._risk_history: dict[int, list] = defaultdict(list)
        self._similarity: np.ndarray | None = None
        self._fleet_patterns: dict[str, int] = {}
        self._risk_delta: dict[int, float] = {}

    def update_drive(self, drive_id: int, risk: float, pattern: str, features: np.ndarray):
        self._risk_history[drive_id].append(risk)
        if len(self._risk_history[drive_id]) > 50:
            self._risk_history[drive_id].pop(0)
        if pattern not in ('NORMAL',):
            self._fleet_patterns[pattern] = self._fleet_patterns.get(pattern, 0) + 1
        if risk > 0.80:
            self._propagate(drive_id, risk, pattern)

    def _propagate(self, source_id: int, source_risk: float, pattern: str):
        delta = source_risk * self.PROPAGATION_FACTOR
        for d in range(self.n_drives):
            if d == source_id:
                continue
            self._risk_delta[d] = min(self._risk_delta.get(d, 0.0) + delta, 0.30)

    def get_adjusted_risk(self, drive_id: int, raw_risk: float) -> float:
        delta = self._risk_delta.get(drive_id, 0.0)
        self._risk_delta[drive_id] = delta * 0.95
        return float(np.clip(raw_risk + delta, 0.0, 1.0))

    def get_fleet_health(self) -> dict:
        avg_risks = {}
        for drive_id, hist in self._risk_history.items():
            if hist:
                avg_risks[drive_id] = round(sum(hist[-5:]) / len(hist[-5:]), 3)
        return {
            'n_drives': self.n_drives,
            'average_fleet_risk': round(np.mean(list(avg_risks.values() or [0])), 3),
            'fleet_patterns_seen': dict(self._fleet_patterns),
            'drives_elevated': sum(1 for d in self._risk_delta if self._risk_delta[d] > 0.05),
            'propagation_active': any(v > 0.01 for v in self._risk_delta.values()),
            'per_drive_risk': avg_risks,
        }

    def get_fleet_alert(self) -> str:
        health = self.get_fleet_health()
        elevated = health['drives_elevated']
        avg = health['average_fleet_risk']
        if avg > 0.70:
            return f'FLEET CRITICAL: {elevated} drives elevated, avg risk {avg:.2f}'
        if avg > 0.40:
            return f'FLEET WARNING: {elevated} drives show elevated risk'
        return 'Fleet healthy'
