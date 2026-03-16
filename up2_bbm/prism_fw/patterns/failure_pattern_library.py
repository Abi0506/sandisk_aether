"""Self-learning NAND degradation pattern library with lightweight clustering."""
from __future__ import annotations

import math
import time
from collections import defaultdict


class FailurePatternLibrary:
    """Stores degradation signatures and discovers unseen failure patterns."""

    MAX_PATTERNS = 1024

    def __init__(self):
        self._patterns: list[dict] = []
        self._next_id = 1

    def add_pattern(
        self,
        feature_vector,
        label: str,
        failure_type: str = 'UNKNOWN',
        degradation_timeline: list[float] | None = None,
        ecc_correction_profile: dict | None = None,
        metadata: dict | None = None,
    ) -> dict:
        vec = self._normalize_vector(feature_vector)
        entry = {
            'id': self._next_id,
            'label': str(label),
            'failure_type': str(failure_type),
            'feature_vector': vec,
            'degradation_timeline': list(degradation_timeline or []),
            'ecc_correction_profile': dict(ecc_correction_profile or {}),
            'metadata': dict(metadata or {}),
            'created_at': time.time(),
            'hits': 0,
        }
        self._next_id += 1
        self._patterns.append(entry)
        if len(self._patterns) > self.MAX_PATTERNS:
            self._patterns = self._patterns[-self.MAX_PATTERNS:]
        return entry

    def find_similar_pattern(self, feature_vector, min_similarity: float = 0.86) -> dict | None:
        vec = self._normalize_vector(feature_vector)
        best = None
        best_score = -1.0

        for pattern in self._patterns:
            score = self._cosine_similarity(vec, pattern['feature_vector'])
            if score > best_score:
                best_score = score
                best = pattern

        if best is None or best_score < min_similarity:
            return None

        best['hits'] = int(best.get('hits', 0)) + 1
        return {
            'id': best['id'],
            'label': best['label'],
            'failure_type': best['failure_type'],
            'similarity': round(best_score, 4),
            'hits': best['hits'],
        }

    def detect_new_pattern(self, feature_vector, eps: float = 0.14, min_pts: int = 4) -> dict:
        """Detect whether sample belongs to known cluster or is novel.

        Returns an object with algorithm hints (DBSCAN/KMeans/Cosine) and action.
        """
        vec = self._normalize_vector(feature_vector)
        if not self._patterns:
            return {
                'is_new': True,
                'method': 'cosine',
                'reason': 'library_empty',
                'cluster_id': None,
            }

        labels = self._dbscan_labels(eps=eps, min_pts=min_pts)
        cluster_centroids = self._centroids_from_labels(labels)

        best_cluster = None
        best_distance = float('inf')
        for cid, centroid in cluster_centroids.items():
            d = self._euclidean_distance(vec, centroid)
            if d < best_distance:
                best_distance = d
                best_cluster = cid

        similar = self.find_similar_pattern(vec, min_similarity=0.82)
        if similar:
            return {
                'is_new': False,
                'method': 'cosine',
                'reason': 'matched_known_pattern',
                'cluster_id': best_cluster,
                'similar_pattern': similar,
            }

        is_new = best_distance > eps
        return {
            'is_new': bool(is_new),
            'method': 'dbscan+kmeans-lite',
            'reason': 'cluster_outlier' if is_new else 'cluster_member',
            'cluster_id': best_cluster,
            'distance_to_cluster': round(best_distance, 4),
        }

    def get_library_snapshot(self, limit: int = 200) -> dict:
        items = self._patterns[-max(1, limit):]
        return {
            'count': len(self._patterns),
            'patterns': [
                {
                    'id': p['id'],
                    'label': p['label'],
                    'failure_type': p['failure_type'],
                    'hits': p.get('hits', 0),
                    'timeline_points': len(p.get('degradation_timeline', [])),
                    'created_at': p['created_at'],
                }
                for p in items
            ],
        }

    def _dbscan_labels(self, eps: float, min_pts: int) -> list[int]:
        vectors = [p['feature_vector'] for p in self._patterns]
        n = len(vectors)
        labels = [-1] * n
        cluster_id = 0

        for i in range(n):
            if labels[i] != -1:
                continue
            neighbors = self._region_query(vectors, i, eps)
            if len(neighbors) < min_pts:
                labels[i] = -2
                continue
            labels[i] = cluster_id
            seeds = list(neighbors)
            k = 0
            while k < len(seeds):
                j = seeds[k]
                if labels[j] == -2:
                    labels[j] = cluster_id
                if labels[j] != -1:
                    k += 1
                    continue
                labels[j] = cluster_id
                j_neighbors = self._region_query(vectors, j, eps)
                if len(j_neighbors) >= min_pts:
                    seeds.extend(x for x in j_neighbors if x not in seeds)
                k += 1
            cluster_id += 1
        return labels

    def _centroids_from_labels(self, labels: list[int]) -> dict[int, list[float]]:
        grouped: dict[int, list[list[float]]] = defaultdict(list)
        for idx, label in enumerate(labels):
            if label >= 0:
                grouped[label].append(self._patterns[idx]['feature_vector'])
        centroids = {}
        for label, members in grouped.items():
            if not members:
                continue
            dim = len(members[0])
            c = [0.0] * dim
            for m in members:
                for i, v in enumerate(m):
                    c[i] += v
            centroids[label] = [x / len(members) for x in c]
        return centroids

    @staticmethod
    def _region_query(vectors: list[list[float]], idx: int, eps: float) -> list[int]:
        base = vectors[idx]
        return [j for j, v in enumerate(vectors) if FailurePatternLibrary._euclidean_distance(base, v) <= eps]

    @staticmethod
    def _normalize_vector(feature_vector) -> list[float]:
        vec = [float(x) for x in list(feature_vector or [])]
        if not vec:
            return [0.0]
        # Keep vector compact and bounded for firmware-like memory constraints.
        if len(vec) > 32:
            vec = vec[:32]
        return [max(0.0, min(1.0, x)) for x in vec]

    @staticmethod
    def _euclidean_distance(a: list[float], b: list[float]) -> float:
        n = min(len(a), len(b))
        if n == 0:
            return 1.0
        return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(n)) / n)

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        n = min(len(a), len(b))
        if n == 0:
            return 0.0
        dot = sum(a[i] * b[i] for i in range(n))
        na = math.sqrt(sum(a[i] * a[i] for i in range(n)))
        nb = math.sqrt(sum(b[i] * b[i] for i in range(n)))
        if na <= 1e-9 or nb <= 1e-9:
            return 0.0
        return max(0.0, min(1.0, dot / (na * nb)))
