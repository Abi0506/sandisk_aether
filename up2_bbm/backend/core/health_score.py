"""Health Score Engine — integer-only composite block health scoring."""
from __future__ import annotations
from .nand_block import NANDBlock


class HealthScoreEngine:
    WEIGHTS = {'ecc': 35, 'pe': 25, 'disturb': 20, 'progtime': 12, 'retention': 8}
    THRESHOLDS = {'pre_bad': 25, 'warning': 50, 'healthy': 75}

    def compute_score(self, block: NANDBlock) -> int:
        # All integer arithmetic, no floating point
        norm_ecc = max(0, 100 - (block.ecc_errors_recent * 100 // 100))
        norm_pe = max(0, 100 - (block.pe_count * 100 // block.pe_max))
        norm_dis = max(0, 100 - (block.read_count * 100 // 50000))
        pdev = int(block.program_time_deviation)
        norm_prog = max(0, 100 - (pdev * 100 // 200))
        norm_ret = 100  # simplified; update from background scrub data

        score = (
            self.WEIGHTS['ecc'] * norm_ecc
            + self.WEIGHTS['pe'] * norm_pe
            + self.WEIGHTS['disturb'] * norm_dis
            + self.WEIGHTS['progtime'] * norm_prog
            + self.WEIGHTS['retention'] * norm_ret
        ) // 100

        block.health_score = max(0, min(100, score))
        return block.health_score

    def get_status(self, score: int) -> str:
        if score < 25:
            return 'RETIRE'
        if score < 50:
            return 'PRE_BAD'
        if score < 75:
            return 'WARNING'
        return 'HEALTHY'
