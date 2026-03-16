"""Workload-aware classifier for PRISM-FW telemetry windows."""
from __future__ import annotations

from collections import Counter


class WorkloadClassifier:
    """Classify SSD workload shape from a sliding telemetry window.

    Labels:
      - SEQUENTIAL_WRITE
      - RANDOM_WRITE
      - READ_HEAVY
      - MIXED_WORKLOAD
    """

    LABELS = (
        'SEQUENTIAL_WRITE',
        'RANDOM_WRITE',
        'READ_HEAVY',
        'MIXED_WORKLOAD',
    )

    def detect_workload(self, telemetry_window) -> dict:
        """Return workload label and confidence from recent telemetry.

        Expected each window item to optionally contain:
        reads, writes, read_lba, write_lba, queue_depth, write_amplification.
        """
        if not telemetry_window:
            return {
                'workload': 'MIXED_WORKLOAD',
                'confidence': 0.3,
                'features': {
                    'read_write_ratio': 1.0,
                    'sequentiality': 0.5,
                    'write_amp_trend': 0.0,
                    'queue_depth_mean': 1.0,
                    'window_size': 0,
                },
            }

        reads = [max(0.0, float(item.get('reads', 0.0))) for item in telemetry_window]
        writes = [max(0.0, float(item.get('writes', 0.0))) for item in telemetry_window]
        qds = [max(0.0, float(item.get('queue_depth', 1.0))) for item in telemetry_window]
        wa = [max(0.0, float(item.get('write_amplification', 1.0))) for item in telemetry_window]

        read_total = sum(reads)
        write_total = sum(writes)
        rw_ratio = read_total / max(1.0, write_total)

        seq_score = self._sequentiality_score(telemetry_window)
        wa_trend = self._slope(wa)
        qd_mean = sum(qds) / max(1, len(qds))

        score_map = {
            'SEQUENTIAL_WRITE': 0.50 * max(0.0, 1.0 - rw_ratio) + 0.40 * seq_score + 0.10 * max(0.0, -wa_trend),
            'RANDOM_WRITE': 0.50 * max(0.0, 1.0 - rw_ratio) + 0.35 * (1.0 - seq_score) + 0.15 * max(0.0, wa_trend),
            'READ_HEAVY': min(1.0, 0.7 * rw_ratio / 3.0 + 0.2 * seq_score + 0.1 * (1.0 / max(1.0, qd_mean))),
            'MIXED_WORKLOAD': 0.40 * (1.0 - abs(rw_ratio - 1.0) / max(1.0, rw_ratio + 1.0)) + 0.30 * (1.0 - abs(seq_score - 0.5) * 2.0) + 0.30 * min(1.0, qd_mean / 8.0),
        }

        # Hard constraints improve stability in borderline windows.
        if rw_ratio >= 2.0:
            score_map['READ_HEAVY'] += 0.25
        if rw_ratio < 0.8 and seq_score >= 0.7:
            score_map['SEQUENTIAL_WRITE'] += 0.20
        if rw_ratio < 0.8 and seq_score <= 0.4 and wa_trend > 0.0:
            score_map['RANDOM_WRITE'] += 0.25

        label = max(score_map, key=score_map.get)
        confidence = self._confidence(score_map)

        return {
            'workload': label,
            'confidence': round(confidence, 3),
            'features': {
                'read_write_ratio': round(rw_ratio, 4),
                'sequentiality': round(seq_score, 4),
                'write_amp_trend': round(wa_trend, 6),
                'queue_depth_mean': round(qd_mean, 4),
                'window_size': len(telemetry_window),
            },
        }

    @staticmethod
    def _slope(values: list[float]) -> float:
        n = len(values)
        if n < 2:
            return 0.0
        sum_x = n * (n - 1) / 2.0
        sum_x2 = n * (n - 1) * (2 * n - 1) / 6.0
        sum_y = sum(values)
        sum_xy = sum(i * v for i, v in enumerate(values))
        denom = n * sum_x2 - sum_x * sum_x
        if abs(denom) < 1e-9:
            return 0.0
        return (n * sum_xy - sum_x * sum_y) / denom

    @staticmethod
    def _confidence(score_map: dict[str, float]) -> float:
        ordered = sorted(score_map.values(), reverse=True)
        if len(ordered) < 2:
            return 0.5
        best, second = ordered[0], ordered[1]
        margin = max(0.0, best - second)
        max_possible = max(0.2, best + second)
        return min(0.99, 0.45 + 0.55 * (margin / max_possible))

    @staticmethod
    def _sequentiality_score(telemetry_window) -> float:
        # Uses LBA stride concentration. Higher means more sequential.
        deltas = []
        last_lba = None
        for item in telemetry_window:
            lba = item.get('write_lba')
            if lba is None:
                lba = item.get('read_lba')
            if lba is None:
                continue
            try:
                lba_int = int(lba)
            except Exception:
                continue
            if last_lba is not None:
                deltas.append(abs(lba_int - last_lba))
            last_lba = lba_int

        if len(deltas) < 2:
            return 0.5

        near_contiguous = sum(1 for d in deltas if d <= 8)
        stride_buckets = Counter(min(255, d // 8) for d in deltas)
        dominant = max(stride_buckets.values()) / max(1, len(deltas))

        seq_ratio = near_contiguous / max(1, len(deltas))
        return max(0.0, min(1.0, 0.7 * seq_ratio + 0.3 * dominant))
