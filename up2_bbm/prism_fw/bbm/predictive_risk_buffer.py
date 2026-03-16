"""Predictive Risk Buffer (PRB) — Tier 5 pre-retirement staging zone.

Blocks predicted to fail within CTF_THRESHOLD P/E cycles enter PRB.
FTL stops assigning new writes to them. Lazy migration runs on idle cycles.
"""
from __future__ import annotations
import heapq
import time

CTF_THRESHOLD = 500   # blocks with fewer than 500 cycles left enter PRB
MAX_PRB_SIZE = 32     # limit PRB to prevent over-aggressive staging


class PredictiveRiskBuffer:
    """Staging zone between healthy and confirmed bad.

    Blocks in PRB are NOT bad — they are at-risk.
    FTL avoids them for new writes. Data lazily migrated.
    """

    def __init__(self):
        self._prb: dict[int, dict] = {}   # block_id -> entry dict
        self._heap: list = []              # min-heap: (ctf, block_id)
        self._migration_count = 0
        self._entry_count = 0

    def evaluate(
        self,
        block_id: int,
        ctf: int,
        ampe_state: str,
        beta_phase: str = 'STABLE',
    ) -> bool:
        """Evaluate whether a block should enter PRB. Returns True if newly added."""
        # Skip: already retired
        if ampe_state in ('RETIRE',):
            return False
        # Skip: already staged
        if block_id in self._prb:
            return False
        # Skip: PRB full
        if len(self._prb) >= MAX_PRB_SIZE:
            return False
        # Enter PRB if CTF < threshold AND in wear-out phase
        # OR if CTF < threshold/2 (very urgent, regardless of phase)
        should_enter = (
            (ctf < CTF_THRESHOLD and beta_phase == 'WEAR_OUT')
            or (ctf < CTF_THRESHOLD // 2)
        )
        if should_enter:
            self._prb[block_id] = {
                'ctf': ctf,
                'entered_at': time.time(),
                'ampe': ampe_state,
                'phase': beta_phase,
            }
            heapq.heappush(self._heap, (ctf, block_id))
            self._entry_count += 1
            return True
        return False

    def should_avoid(self, block_id: int) -> bool:
        """FTL calls this to check if block should be avoided for new writes."""
        return block_id in self._prb

    def get_migration_queue(self, n: int = 5) -> list[int]:
        """Return up to n block_ids with lowest CTF for lazy migration."""
        return [
            bid for _, bid in heapq.nsmallest(n * 2, self._heap)
            if bid in self._prb
        ][:n]

    def mark_migrated(self, block_id: int):
        """Mark block data as fully migrated. Remove from PRB."""
        self._prb.pop(block_id, None)
        self._migration_count += 1

    def escalate_to_bbt(self, block_id: int) -> bool:
        """Called when a PRB block actually fails — promote to BBT."""
        if block_id in self._prb:
            self._prb.pop(block_id, None)
            return True
        return False

    @property
    def size(self) -> int:
        return len(self._prb)

    def get_stats(self) -> dict:
        return {
            'prb_count': len(self._prb),
            'total_entries': self._entry_count,
            'migrations': self._migration_count,
            'ctf_threshold': CTF_THRESHOLD,
            'blocks': list(self._prb.keys())[:10],
        }
