"""Outcome Tracker — feedback loop monitoring migration destination health."""
from __future__ import annotations
import time


class OutcomeTracker:
    """Monitors risk score changes of migration destination blocks
    after migration completes.

    If destination R increases by >0.10 within 500 cycles of receiving
    migrated data, records as migration_induced_stress event.

    After 3 such events from the same source zone, recommends spreading
    writes across more destinations.
    """

    STRESS_THRESHOLD = 0.10
    MONITOR_CYCLES = 500

    def __init__(self):
        self._tracked_migrations: list[dict] = []
        self._stress_events: list[dict] = []
        self._zone_stress_count: dict[int, int] = {}
        self._recommendations: list[dict] = []

    def record(
        self,
        job_id: int,
        src_block: int,
        dst_blocks: list[int],
        dst_initial_R: dict[int, float] | None = None,
    ) -> None:
        """Record a completed migration for outcome tracking.

        Args:
            job_id: Migration job ID
            src_block: Source block PBA
            dst_blocks: List of destination block PBAs
            dst_initial_R: Initial risk scores of destination blocks
        """
        if dst_initial_R is None:
            dst_initial_R = {}

        self._tracked_migrations.append({
            'job_id': job_id,
            'src_block': src_block,
            'src_zone': src_block // 64,
            'dst_blocks': list(dst_blocks),
            'dst_initial_R': dict(dst_initial_R),
            'recorded_at': time.time(),
            'cycles_at_record': 0,
            'checked': False,
        })

    def check_destinations(
        self,
        block_risks: dict[int, float],
        current_cycle: int = 0,
    ) -> list[dict]:
        """Check tracked migration destinations for stress events.

        Args:
            block_risks: Current risk scores for all blocks {block_id: R}
            current_cycle: Current simulation cycle count

        Returns:
            List of newly detected stress events
        """
        new_events = []

        for migration in self._tracked_migrations:
            if migration['checked']:
                continue

            for dst_block in migration['dst_blocks']:
                initial_R = migration['dst_initial_R'].get(dst_block, 0.0)
                current_R = block_risks.get(dst_block, 0.0)
                delta_R = current_R - initial_R

                if delta_R > self.STRESS_THRESHOLD:
                    event = {
                        'job_id': migration['job_id'],
                        'src_block': migration['src_block'],
                        'dst_block': dst_block,
                        'initial_R': round(initial_R, 4),
                        'current_R': round(current_R, 4),
                        'delta_R': round(delta_R, 4),
                        'src_zone': migration['src_zone'],
                        'detected_at': time.time(),
                    }
                    self._stress_events.append(event)
                    new_events.append(event)

                    # Track per-zone stress
                    zone = migration['src_zone']
                    self._zone_stress_count[zone] = self._zone_stress_count.get(zone, 0) + 1

                    # Generate recommendation after 3 events from same zone
                    if self._zone_stress_count[zone] >= 3:
                        self._recommendations.append({
                            'zone': zone,
                            'stress_count': self._zone_stress_count[zone],
                            'recommendation': 'SPREAD_DESTINATIONS',
                            'detail': f'Zone {zone} has {self._zone_stress_count[zone]} stress events. '
                                      'Spread migrations across more destination blocks.',
                            'timestamp': time.time(),
                        })

            migration['checked'] = True

        return new_events

    def get_adaptation_recommendations(self) -> dict:
        """Get recommendations for migration strategy adjustments.

        Returns:
            Dictionary with zone-level recommendations
        """
        return {
            'stress_events_total': len(self._stress_events),
            'zone_stress_counts': dict(self._zone_stress_count),
            'recommendations': list(self._recommendations),
            'tracked_migrations': len(self._tracked_migrations),
        }

    def get_recent_stress_events(self, n: int = 20) -> list[dict]:
        """Return last N stress events."""
        return self._stress_events[-n:]
