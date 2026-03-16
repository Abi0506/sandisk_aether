"""Cross-drive pattern analysis using K-Means and DBSCAN."""
from __future__ import annotations

from statistics import mean, pstdev

import numpy as np
from sklearn.cluster import DBSCAN, KMeans


class FleetPatternAnalyzer:
    def extract_features(self, fleet_data: dict[int, list | tuple]) -> dict:
        vectors: list[list[float]] = []
        drive_ids: list[int] = []

        for drive_id, history in fleet_data.items():
            hist = list(history)
            if len(hist) < 3:
                continue

            rber_vals = [float(x.get("RBER", 0.0)) for x in hist]
            ecc_vals = [float(x.get("ECC_corrections", 0.0)) for x in hist]
            fail_vals = [float(x.get("block_retirement_rate", 0.0)) for x in hist]
            lat_vals = [float(x.get("latency_deviation", 0.0)) for x in hist]

            feat = [
                self._slope(rber_vals),
                self._slope(ecc_vals),
                self._slope(fail_vals),
                pstdev(lat_vals) if len(lat_vals) > 1 else 0.0,
            ]
            vectors.append(feat)
            drive_ids.append(int(drive_id))

        return {
            "drive_ids": drive_ids,
            "X": np.array(vectors, dtype=np.float64) if vectors else np.zeros((0, 4), dtype=np.float64),
        }

    def run_kmeans_clustering(self, X: np.ndarray, n_clusters: int = 2) -> dict:
        if X.shape[0] < max(2, n_clusters):
            return {"labels": [], "centers": []}

        model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = model.fit_predict(X)
        return {
            "labels": labels.tolist(),
            "centers": model.cluster_centers_.tolist(),
        }

    def run_dbscan_detection(self, X: np.ndarray, eps: float = 0.35, min_samples: int = 2) -> dict:
        if X.shape[0] < min_samples:
            return {"labels": []}
        model = DBSCAN(eps=eps, min_samples=min_samples)
        labels = model.fit_predict(X)
        return {"labels": labels.tolist()}

    def detect_abnormal_clusters(self, features: dict, kmeans: dict, dbscan: dict) -> dict:
        drive_ids = features.get("drive_ids", [])
        X = features.get("X")
        if X is None or X.shape[0] == 0:
            return {"anomaly_detected": False, "abnormal_drives": [], "clusters": {}}

        km_labels = kmeans.get("labels", [])
        db_labels = dbscan.get("labels", [])
        clusters: dict[int, list[int]] = {}
        for i, label in enumerate(km_labels):
            clusters.setdefault(int(label), []).append(drive_ids[i])

        intensity = np.linalg.norm(X, axis=1)
        thresh = float(mean(intensity) + (np.std(intensity) * 0.75))

        abnormal = set()
        for i, score in enumerate(intensity):
            if score > thresh:
                abnormal.add(drive_ids[i])
            if i < len(db_labels) and db_labels[i] == -1:
                abnormal.add(drive_ids[i])

        return {
            "anomaly_detected": len(abnormal) > 0,
            "abnormal_drives": sorted(abnormal),
            "clusters": {str(k): v for k, v in clusters.items()},
            "intensity_threshold": round(thresh, 6),
        }

    @staticmethod
    def _slope(values: list[float]) -> float:
        n = len(values)
        if n < 2:
            return 0.0
        sx = n * (n - 1) / 2.0
        sxx = n * (n - 1) * (2 * n - 1) / 6.0
        sy = float(sum(values))
        sxy = float(sum(i * v for i, v in enumerate(values)))
        denom = n * sxx - sx * sx
        if abs(denom) < 1e-12:
            return 0.0
        return (n * sxy - sx * sy) / denom
