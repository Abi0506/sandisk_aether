"""Traditional flat 2-bit array Bad Block Table — baseline for comparison."""
from __future__ import annotations
import numpy as np


class BaselineBBT:
    GOOD = 0b11
    FACTORY_BAD = 0b00
    RUNTIME_BAD = 0b01

    def __init__(self, total_blocks: int):
        self.table = np.full(total_blocks, self.GOOD, dtype=np.uint8)
        self.update_count = 0
        self.erase_count = 0  # each update triggers one erase
        self.query_count = 0
        self.query_latencies_ns: list[float] = []

    def is_bad(self, pba: int) -> bool:
        self.query_count += 1
        result = self.table[pba] != self.GOOD
        # Simulate SRAM array access: ~50ns baseline
        self.query_latencies_ns.append(50 + np.random.exponential(5))
        return result

    def mark_bad(self, pba: int, factory: bool = False) -> None:
        self.table[pba] = self.FACTORY_BAD if factory else self.RUNTIME_BAD
        self.update_count += 1
        self.erase_count += 1  # each update = one NAND erase cycle

    @property
    def memory_bytes(self) -> int:
        return len(self.table)  # 1 byte per block
