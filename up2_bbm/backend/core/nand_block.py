"""NANDBlock dataclass — physical block state tracking."""
from __future__ import annotations
from dataclasses import dataclass, field
import math


@dataclass
class NANDBlock:
    pba: int                                    # Physical Block Address
    pe_count: int = 0                           # Program/Erase cycle count
    pe_max: int = 3000                          # Rated max P/E cycles (TLC default)
    ecc_errors_total: int = 0                   # Cumulative bit errors corrected
    ecc_errors_recent: int = 0                  # Errors in last 100 reads (sliding window)
    read_count: int = 0                         # Reads since last erase (read disturb)
    last_erase_latency_us: float = 100.0        # Microseconds
    program_times: list = field(default_factory=list)  # Last 20 prog times
    is_factory_bad: bool = False
    is_runtime_bad: bool = False
    is_pre_bad: bool = False                    # Flagged by ML before hard failure
    health_score: int = 100                     # 0–100 composite integer score
    wl_bitmap: int = 0xFFFFFFFF                 # 32-bit word-line health (1=good, 0=bad)
    zone_id: int = 0                            # Which zone this block belongs to
    temperature_c: float = 40.0                 # Block temperature (Arrhenius model)
    _cached_latency_ns: float = 0.0            # Cached latency for feature extraction
    _cached_at_pe: int = -1                    # PE count when cache was last updated

    @property
    def is_bad(self) -> bool:
        return self.is_factory_bad or self.is_runtime_bad

    @property
    def program_time_deviation(self) -> float:
        if len(self.program_times) < 4:
            return 0.0
        mean = sum(self.program_times) / len(self.program_times)
        if mean == 0:
            return 0.0
        variance = sum((t - mean) ** 2 for t in self.program_times) / len(self.program_times)
        std = math.sqrt(variance)
        return std / mean * 100.0  # as percentage

    @property
    def avg_ecc_per_read(self) -> float:
        return self.ecc_errors_total / max(self.read_count, 1)

    def to_dict(self) -> dict:
        return {
            'pba': self.pba,
            'pe_count': self.pe_count,
            'pe_max': self.pe_max,
            'health_score': self.health_score,
            'is_factory_bad': self.is_factory_bad,
            'is_runtime_bad': self.is_runtime_bad,
            'is_pre_bad': self.is_pre_bad,
            'ecc_errors_recent': self.ecc_errors_recent,
            'ecc_errors_total': self.ecc_errors_total,
            'last_erase_latency_us': round(self.last_erase_latency_us, 2),
            'read_count': self.read_count,
            'wl_bitmap': self.wl_bitmap,
            'zone_id': self.zone_id,
            'temperature_c': round(self.temperature_c, 1),
            'program_time_deviation': round(self.program_time_deviation, 2),
            'avg_ecc_per_read': round(self.avg_ecc_per_read, 4),
        }
