"""SMART integrity validator comparing reported SMART data with telemetry behavior."""
from __future__ import annotations

import time


class SmartIntegrityValidator:
    """Rule-based SMART integrity verification.

    Verdicts:
      - VALID
      - INCONSISTENT
      - CORRUPTED
    """

    def __init__(self):
        self._history: list[dict] = []
        self._latest: dict = {
            'status': 'VALID',
            'reasons': [],
            'score': 0.0,
            'timestamp': time.time(),
        }

    def validate(self, smart_data: dict, telemetry_data: dict) -> dict:
        smart_error = float(smart_data.get('error_rate', 0.0))
        smart_latency = float(smart_data.get('latency_index', 0.0))
        smart_ecc = float(smart_data.get('ecc_corrections', 0.0))

        tel_error = float(telemetry_data.get('error_rate', 0.0))
        tel_latency = float(telemetry_data.get('latency_index', 0.0))
        tel_ecc = float(telemetry_data.get('ecc_corrections', 0.0))
        tel_wear = float(telemetry_data.get('wear_ratio', 0.0))

        reasons = []
        severity_score = 0.0

        # SMART low error rate but telemetry says heavy ECC + latency drift.
        if smart_error < 0.20 and tel_ecc > 0.60 and tel_latency > 0.65:
            reasons.append('smart_low_error_but_telemetry_high_ecc_latency')
            severity_score += 0.55

        # SMART low ECC corrections while telemetry ECC is high.
        if smart_ecc < 0.25 and tel_ecc > 0.70:
            reasons.append('smart_ecc_underreports_telemetry')
            severity_score += 0.35

        # SMART latency too optimistic for high wear.
        if tel_wear > 0.70 and smart_latency < 0.30 and tel_latency > 0.60:
            reasons.append('smart_latency_mismatch_with_wear')
            severity_score += 0.30

        # Telemetry and SMART directionally opposite under high stress.
        if tel_error > 0.70 and smart_error < 0.15:
            reasons.append('error_direction_mismatch')
            severity_score += 0.40

        if severity_score >= 0.85:
            status = 'CORRUPTED'
        elif severity_score >= 0.30:
            status = 'INCONSISTENT'
        else:
            status = 'VALID'

        result = {
            'status': status,
            'reasons': reasons,
            'score': round(min(1.0, severity_score), 4),
            'timestamp': time.time(),
            'inputs': {
                'smart': {
                    'error_rate': round(smart_error, 4),
                    'latency_index': round(smart_latency, 4),
                    'ecc_corrections': round(smart_ecc, 4),
                },
                'telemetry': {
                    'error_rate': round(tel_error, 4),
                    'latency_index': round(tel_latency, 4),
                    'ecc_corrections': round(tel_ecc, 4),
                    'wear_ratio': round(tel_wear, 4),
                },
            },
        }

        self._latest = result
        self._history.append(result)
        if len(self._history) > 500:
            self._history = self._history[-500:]

        return result

    def get_latest(self) -> dict:
        return dict(self._latest)

    def get_summary(self, limit: int = 100) -> dict:
        recent = self._history[-max(1, limit):]
        counts = {'VALID': 0, 'INCONSISTENT': 0, 'CORRUPTED': 0}
        for item in recent:
            status = item.get('status', 'VALID')
            counts[status] = counts.get(status, 0) + 1
        return {
            'latest': dict(self._latest),
            'counts': counts,
            'samples': len(recent),
            'history': list(recent),
        }
