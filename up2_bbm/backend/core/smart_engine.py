"""Compatibility adapter for legacy SMART engine imports."""
from __future__ import annotations


class SMARTEngine:
    """Compute SMART-like attributes from simulator and BBM state."""

    def __init__(self, simulator=None, bbt_engine=None):
        self.simulator = simulator
        self.bbt_engine = bbt_engine

    def bind(self, simulator=None, bbt_engine=None) -> None:
        if simulator is not None:
            self.simulator = simulator
        if bbt_engine is not None:
            self.bbt_engine = bbt_engine

    def get_attributes(self) -> dict:
        if self.simulator is None:
            return {
                "5_Reallocated_Sector_Ct": 0,
                "177_Wear_Leveling_Count": 0,
                "194_Temperature_Celsius": 35,
                "231_SSD_Life_Left": 100,
                "233_Media_Wearout_Indicator": 100,
            }

        blocks = self.simulator.physics.blocks
        total = max(1, len(blocks))

        retired = len(getattr(self.simulator.up2, "bad_blocks", set()))
        avg_pe = sum(b.pe_count for b in blocks) / total
        rated_pe = blocks[0].pe_max if blocks else 3000
        wear_level = int(avg_pe / max(1, rated_pe) * 100)

        max_ecr = max((b.pe_count / max(1, b.pe_max) for b in blocks), default=0.0)
        temp_c = int(35 + 30 * max_ecr)

        life_left = max(0, int(100 - (avg_pe / max(1, rated_pe)) * 100))
        wearout = max(1, int(100 - (avg_pe / max(1, rated_pe)) * 100))

        return {
            "5_Reallocated_Sector_Ct": retired,
            "177_Wear_Leveling_Count": wear_level,
            "194_Temperature_Celsius": temp_c,
            "231_SSD_Life_Left": life_left,
            "233_Media_Wearout_Indicator": wearout,
        }

