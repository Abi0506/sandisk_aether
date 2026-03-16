import gc
from dataclasses import dataclass

import numpy as np


@dataclass
class MemoryConfig:
    max_history_per_block: int = 20
    max_feature_cache_mb: float = 50.0
    gc_every_n_steps: int = 50
    use_float16: bool = True
    lazy_feature_compute: bool = True
    top_risk_fraction: float = 0.20


_CONFIG = MemoryConfig()


def get_config() -> MemoryConfig:
    return _CONFIG


def set_config(**kwargs):
    for k, v in kwargs.items():
        setattr(_CONFIG, k, v)


def estimate_usage_mb(n_blocks: int, n_features: int, history: int, dtype_bytes: int = 2) -> float:
    return (n_blocks * n_features * history * dtype_bytes) / (1024 ** 2)


class BlockFeatureCache:
    """
    Memory-capped feature cache.
    Stores features as float16 and evicts oldest entries.
    """

    def __init__(self, max_mb: float = 50.0):
        self._cache: dict[int, np.ndarray] = {}
        self._max_bytes = int(max_mb * 1024 * 1024)
        self._current_bytes = 0
        self._access_order: list[int] = []

    def put(self, block_id: int, features: np.ndarray):
        arr = features.astype(np.float16)
        nbytes = arr.nbytes
        while self._current_bytes + nbytes > self._max_bytes and self._access_order:
            evict_id = self._access_order.pop(0)
            evicted = self._cache.pop(evict_id, None)
            if evicted is not None:
                self._current_bytes -= evicted.nbytes
        prev = self._cache.get(block_id)
        if prev is not None:
            self._current_bytes -= prev.nbytes
            try:
                self._access_order.remove(block_id)
            except ValueError:
                pass
        self._cache[block_id] = arr
        self._current_bytes += nbytes
        self._access_order.append(block_id)

    def get(self, block_id: int) -> np.ndarray | None:
        arr = self._cache.get(block_id)
        if arr is not None:
            return arr.astype(np.float32)
        return None

    @property
    def usage_mb(self) -> float:
        return self._current_bytes / (1024 ** 2)

    def clear(self):
        self._cache.clear()
        self._current_bytes = 0
        self._access_order.clear()
        gc.collect()


GLOBAL_CACHE = BlockFeatureCache(max_mb=50.0)
