"""Zone-Structured Log — append-only persistence layer simulating NAND zones."""
from __future__ import annotations
import os
import math


class ZoneStructuredLog:
    def __init__(
        self,
        total_blocks: int,
        blocks_per_zone: int = 1024,
        log_dir: str = './sim_nand_log',
    ):
        self.blocks_per_zone = blocks_per_zone
        self.n_zones = math.ceil(total_blocks / blocks_per_zone)
        self.zone_logs: dict[int, list] = {}
        self.erase_count_traditional = 0  # tracks baseline BBT erases
        self.append_count_up2 = 0         # tracks UP²-BBM log appends
        self.compact_threshold = 0.75

        os.makedirs(log_dir, exist_ok=True)
        self.log_dir = log_dir

    def append_entry(
        self,
        pba: int,
        event_type: str,
        timestamp: float,
        is_predictive: bool,
    ) -> None:
        zone_id = pba // self.blocks_per_zone
        entry = {
            'pba': pba,
            'event': event_type,
            'ts': timestamp,
            'predictive': is_predictive,
            'crc': (pba ^ int(timestamp)) & 0xFF,
        }
        self.zone_logs.setdefault(zone_id, []).append(entry)
        self.append_count_up2 += 1
        # Traditional BBT would erase+rewrite here
        self.erase_count_traditional += 1

        # Check if compaction needed
        if len(self.zone_logs[zone_id]) > 800:
            self._compact_zone(zone_id)

    def _compact_zone(self, zone_id: int) -> None:
        entries = self.zone_logs[zone_id]
        latest: dict[int, dict] = {}
        for e in entries:
            latest[e['pba']] = e
        self.zone_logs[zone_id] = list(latest.values())

    def replay_since(self, sequence_number: int) -> list:
        all_entries: list[dict] = []
        for entries in self.zone_logs.values():
            all_entries.extend(entries[sequence_number:])
        return sorted(all_entries, key=lambda e: e['ts'])

    @property
    def wear_ratio(self) -> float:
        if self.append_count_up2 == 0:
            return 1.0
        return self.erase_count_traditional / max(1, self.append_count_up2 // 1000)
