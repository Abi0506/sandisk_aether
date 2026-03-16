"""SMART Collector — maps PRISM-FW internal metrics to SMART attribute format."""
from __future__ import annotations
import struct


class SmartCollector:
    """Maps PRISM-FW internal metrics to standard SMART attributes
    and NVMe vendor-specific log page 0xC0.
    """

    def __init__(self, prism_engine=None):
        self._engine = prism_engine

    def set_engine(self, engine) -> None:
        self._engine = engine

    def get_standard_smart(self) -> dict:
        """Generate standard SMART attribute dictionary.

        Attributes:
            5   Reallocated_Sector_Ct — BBM retired block count
            177 Wear_Leveling_Count — avg erase count / rated_pe * 100
            194 Temperature_Celsius — estimated temperature
            231 SSD_Life_Left — 100 - (aggregate_R_mean * 100)
            233 Media_Wearout_Indicator — max(1, 100 - ECR*100)
        """
        if self._engine is None:
            return self._empty_smart()

        blocks = self._engine.nand_sim.blocks
        total = len(blocks)

        # Attr 5: Reallocated Sector Count
        retired = len(self._engine.bbm.bad_blocks)

        # Attr 177: Wear Leveling Count
        avg_pe = sum(b.pe_count for b in blocks) / max(1, total)
        rated_pe = blocks[0].pe_max if blocks else 3000
        wear_level = int(avg_pe / rated_pe * 100)

        # Attr 194: Temperature (estimated)
        max_ecr = max((b.pe_count / max(1, b.pe_max) for b in blocks), default=0)
        temp = int(35 + 30 * max_ecr)

        # Attr 231: SSD Life Left
        risk_scores = list(self._engine._last_risk_scores.values()) if hasattr(self._engine, '_last_risk_scores') else []
        if risk_scores:
            r_mean = sum(risk_scores) / len(risk_scores)
        else:
            r_mean = 0.0
        life_left = max(0, int(100 - r_mean * 100))

        # Attr 233: Media Wearout Indicator
        avg_ecr = avg_pe / rated_pe
        wearout = max(1, int(100 - avg_ecr * 100))

        return {
            '5_Reallocated_Sector_Ct': retired,
            '177_Wear_Leveling_Count': wear_level,
            '194_Temperature_Celsius': temp,
            '231_SSD_Life_Left': life_left,
            '233_Media_Wearout_Indicator': wearout,
        }

    def get_nvme_log_page_0xC0(self) -> bytes:
        """Generate vendor-specific NVMe log page 0xC0 (12-byte payload).

        Format:
            [predictive_risk_level: 1B (0-255 from R)]
            [fraction_prebad_blocks: 1B]
            [earliest_predicted_failure_cycles: 4B uint32]
            [beta_shape_parameter: 2B fixed-point]
            [top3_signal_contributors: 3 × (signal_id:1B, weight:1B) = 6B]
        Total: 14 bytes (rounded from 12 spec — using 14 for full info)
        """
        if self._engine is None:
            return b'\x00' * 12

        risk_scores = getattr(self._engine, '_last_risk_scores', {})
        if risk_scores:
            max_R = max(risk_scores.values())
            mean_R = sum(risk_scores.values()) / len(risk_scores)
        else:
            max_R = 0.0
            mean_R = 0.0

        # Predictive risk level (0-255)
        risk_level = min(255, int(max_R * 255))

        # Fraction pre-bad blocks
        blocks = self._engine.nand_sim.blocks
        total = max(1, len(blocks))
        prebad = sum(1 for b in blocks if b.is_pre_bad)
        frac_prebad = min(255, int(prebad / total * 255))

        # Earliest predicted failure (use min cycles for highest risk block)
        earliest = 0xFFFFFFFF  # no failure predicted
        for bid, r in risk_scores.items():
            if r > 0.5:
                block = blocks[bid] if bid < len(blocks) else None
                if block:
                    remaining = max(0, block.pe_max - block.pe_count)
                    earliest = min(earliest, remaining)

        # Beta shape parameter (fixed-point: value * 100)
        betas = []
        if hasattr(self._engine, 'weibull_tracker'):
            for bid in risk_scores:
                betas.append(self._engine.weibull_tracker.get_beta(bid))
        avg_beta = sum(betas) / max(1, len(betas)) if betas else 1.0
        beta_fp = min(65535, int(avg_beta * 100))

        # Top 3 signal contributors (from highest-risk block)
        top3 = [(0, 0), (0, 0), (0, 0)]
        if risk_scores:
            top_block = max(risk_scores, key=risk_scores.get)
            contributions = self._engine.fusion_engine.get_contributions(top_block)
            sorted_signals = sorted(contributions.items(), key=lambda x: x[1], reverse=True)
            signal_id_map = {
                'S1_ECR': 1, 'S2_ECD': 2, 'S3_RDA': 3, 'S4_PLD': 4, 'S5_VSI': 5,
                'S6_TSS': 6, 'S7_WLG': 7, 'S8_CMR': 8, 'S9_RGV': 9, 'S10_LID': 10,
            }
            for i, (name, weight) in enumerate(sorted_signals[:3]):
                sig_id = signal_id_map.get(name, 0)
                w = min(255, int(weight * 255))
                top3[i] = (sig_id, w)

        # Pack 12 bytes
        payload = struct.pack('<BBIHBBBBBB',
            risk_level,           # 1B
            frac_prebad,          # 1B
            earliest,             # 4B uint32
            beta_fp,              # 2B uint16
            top3[0][0],           # 1B signal_id
            top3[0][1],           # 1B weight
            top3[1][0],           # 1B signal_id
            top3[1][1],           # 1B weight — total 12B
            top3[2][0],           # 1B signal_id (padding/extra)
            top3[2][1],           # 1B weight (padding/extra) — 14B total
        )
        return payload[:12]

    @staticmethod
    def _empty_smart() -> dict:
        return {
            '5_Reallocated_Sector_Ct': 0,
            '177_Wear_Leveling_Count': 0,
            '194_Temperature_Celsius': 35,
            '231_SSD_Life_Left': 100,
            '233_Media_Wearout_Indicator': 100,
        }
