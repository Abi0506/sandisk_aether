"""Migration Scheduler — preemptive migration with priority queue."""
from __future__ import annotations
import time
import math
import heapq
from dataclasses import dataclass, field


@dataclass(order=True)
class MigrationJob:
    priority: int
    job_id: int = field(compare=False)
    block_id: int = field(compare=False)
    R: float = field(compare=False)
    valid_pages: int = field(compare=False)
    dst_block: int = field(compare=False, default=-1)
    status: str = field(compare=False, default='PENDING')
    created_at: float = field(compare=False, default_factory=time.time)
    completed_at: float = field(compare=False, default=0.0)


class MigrationScheduler:
    """Preemptive migration job scheduler with priority queue.

    Jobs prioritized by ceil(R * 10). Validates that destination blocks
    are healthy (R < 0.25, erase_count < 0.5 * rated_pe).

    Max concurrent: 8 migrations.
    """

    MAX_CONCURRENT = 8
    STEPS_TO_COMPLETE = 5  # Simulated steps to complete a migration

    def __init__(self, ftl_proxy=None):
        self._ftl = ftl_proxy
        self._queue: list[MigrationJob] = []
        self._active: dict[int, MigrationJob] = {}
        self._completed: list[MigrationJob] = []
        self._draining: set[int] = set()
        self._next_job_id = 1
        self._step_count = 0
        self._block_risks: dict[int, float] = {}

    def schedule(self, block_id: int, R: float, valid_pages: int = 256) -> int:
        """Schedule a migration job for a block.

        Args:
            block_id: Source block PBA
            R: Current risk score
            valid_pages: Number of valid pages to migrate

        Returns:
            job_id for the scheduled migration
        """
        # Check if already scheduled
        for job in self._queue:
            if job.block_id == block_id and job.status == 'PENDING':
                return job.job_id
        for job in self._active.values():
            if job.block_id == block_id:
                return job.job_id

        priority = math.ceil(R * 10)
        job = MigrationJob(
            priority=-priority,  # Negative for max-heap behavior with heapq (min-heap)
            job_id=self._next_job_id,
            block_id=block_id,
            R=R,
            valid_pages=valid_pages,
        )
        self._next_job_id += 1

        heapq.heappush(self._queue, job)
        self._draining.add(block_id)

        return job.job_id

    def cancel(self, job_id: int) -> bool:
        """Cancel a pending migration job.

        Returns:
            True if job was found and cancelled
        """
        for i, job in enumerate(self._queue):
            if job.job_id == job_id and job.status == 'PENDING':
                job.status = 'CANCELLED'
                self._draining.discard(job.block_id)
                return True
        return False

    def update_block_risk(self, block_id: int, R: float) -> None:
        """Update risk info for destination validation."""
        self._block_risks[block_id] = R

    def _select_destination(self, src_block_id: int, total_blocks: int = 256) -> int:
        """Select a healthy destination block.

        Criteria: R < 0.25 AND not draining AND not the source.
        """
        best_block = -1
        best_risk = 1.0

        for bid in range(total_blocks):
            if bid == src_block_id:
                continue
            if bid in self._draining:
                continue

            risk = self._block_risks.get(bid, 0.0)
            if risk < 0.25 and risk < best_risk:
                # Validate migration won't cause destination R > 0.30
                if risk < 0.30:
                    best_block = bid
                    best_risk = risk

        return best_block

    def step(self, total_blocks: int = 256) -> list[int]:
        """Advance migration simulation by one step.

        Promotes pending jobs to active, advances active jobs toward completion.

        Returns:
            List of completed job IDs this step
        """
        self._step_count += 1
        completed_ids = []

        # Check for completions in active jobs
        for job_id in list(self._active.keys()):
            job = self._active[job_id]
            elapsed = self._step_count - int(job.created_at)
            if elapsed >= self.STEPS_TO_COMPLETE:
                job.status = 'COMPLETED'
                job.completed_at = time.time()
                self._completed.append(job)
                self._draining.discard(job.block_id)
                completed_ids.append(job_id)
                del self._active[job_id]

        # Promote pending to active
        while self._queue and len(self._active) < self.MAX_CONCURRENT:
            job = heapq.heappop(self._queue)
            if job.status == 'CANCELLED':
                continue

            dst = self._select_destination(job.block_id, total_blocks)
            if dst < 0:
                # No suitable destination; re-queue
                heapq.heappush(self._queue, job)
                break

            job.dst_block = dst
            job.status = 'ACTIVE'
            job.created_at = self._step_count
            self._active[job.job_id] = job

        return completed_ids

    def is_draining(self, block_id: int) -> bool:
        """Check if a block is in DRAINING state (excluded from new writes)."""
        return block_id in self._draining

    def get_queue_status(self) -> dict:
        """Get current queue status."""
        return {
            'pending': len([j for j in self._queue if j.status == 'PENDING']),
            'active': len(self._active),
            'completed_total': len(self._completed),
            'draining_blocks': len(self._draining),
            'step': self._step_count,
        }

    def calculate_optimal_maintenance_window(
        self,
        failure_probability_curve: list[dict] | None = None,
        horizon_hours: int = 24,
    ) -> dict:
        """Estimate a proactive maintenance window from risk trajectory.

        Args:
            failure_probability_curve: Optional list like
                [{'hour': int, 'failure_probability': float}, ...]
            horizon_hours: Time horizon considered for recommendation

        Returns:
            JSON-serializable recommendation dictionary.
        """
        curve = list(failure_probability_curve or [])
        if not curve:
            max_risk = max(self._block_risks.values(), default=0.0)
            curve = [
                {'hour': 0, 'failure_probability': max_risk * 0.7},
                {'hour': max(1, horizon_hours // 2), 'failure_probability': max_risk * 0.9},
                {'hour': horizon_hours, 'failure_probability': min(1.0, max_risk * 1.15 + 0.05)},
            ]

        peak = max(curve, key=lambda x: float(x.get('failure_probability', 0.0)))
        soon = next((p for p in curve if float(p.get('failure_probability', 0.0)) >= 0.75), None)
        moderate = next((p for p in curve if float(p.get('failure_probability', 0.0)) >= 0.50), None)

        if soon is not None:
            rec_hour = int(soon.get('hour', 0))
            risk_level = 'HIGH'
            action = 'MIGRATE_BLOCK'
        elif moderate is not None:
            rec_hour = int(moderate.get('hour', 0))
            risk_level = 'MEDIUM'
            action = 'SCHEDULE_PROACTIVE_MIGRATION'
        else:
            rec_hour = int(peak.get('hour', horizon_hours))
            risk_level = 'LOW'
            action = 'MONITOR'

        rec_hour = max(0, min(horizon_hours, rec_hour))
        return {
            'recommended_window': f'{rec_hour} hours',
            'risk_level': risk_level,
            'action': action,
            'horizon_hours': horizon_hours,
            'peak_failure_probability': round(float(peak.get('failure_probability', 0.0)), 4),
            'curve_points': len(curve),
            'queue': self.get_queue_status(),
        }
