"""Policy Engine — risk-stratified 5-tier maintenance policy with hysteresis."""
from __future__ import annotations
import time
from dataclasses import dataclass, field


@dataclass
class PolicyAction:
    """Represents a maintenance action decision from AMPE."""
    block_id: int
    state: str
    actions: list[str] = field(default_factory=list)
    R: float = 0.0
    R_lo: float = 0.0
    R_hi: float = 0.0
    timestamp: float = 0.0


class PolicyEngine:
    """Risk-stratified policy engine with 5 tiers and hysteresis.

    Policy Table:
        R < 0.25         → NORMAL: telemetry every 1000 cycles
        0.25 ≤ R < 0.50  → ELEVATED_MONITORING: telemetry every 250 cycles, set rhb_flag
        0.50 ≤ R < 0.70  → ACTIVE_MITIGATION: migration, ECC +10%, write quota -50%
        0.70 ≤ R < 0.85  → AGGRESSIVE_INTERVENTION: priority migration, HERALD alert, ECC +20%
        R ≥ 0.85         → IMMEDIATE_RETIREMENT: complete migration, BBM retirement

    Hysteresis: block must exceed threshold for 3 consecutive evaluations
    before state escalation.
    """

    TIER_THRESHOLDS = [0.25, 0.50, 0.70, 0.85]
    TIER_NAMES = [
        'NORMAL',
        'ELEVATED_MONITORING',
        'ACTIVE_MITIGATION',
        'AGGRESSIVE_INTERVENTION',
        'IMMEDIATE_RETIREMENT',
    ]
    HYSTERESIS_COUNT = 3
    MAX_CONCURRENT_MIGRATIONS = 8

    def __init__(self, bbm=None, herald=None):
        self._bbm = bbm
        self._herald = herald
        self._block_state: dict[int, str] = {}
        self._consecutive_exceed: dict[int, int] = {}
        self._action_log: list[dict] = []
        self._active_migrations: int = 0

    def evaluate(
        self,
        block_id: int,
        R: float,
        R_lo: float,
        R_hi: float,
        workload_label: str = 'MIXED_WORKLOAD',
        workload_confidence: float = 0.5,
    ) -> PolicyAction:
        """Evaluate risk and determine maintenance action.

        Args:
            block_id: Physical Block Address
            R: Risk score in [0, 1]
            R_lo: Lower confidence bound
            R_hi: Upper confidence bound

        Returns:
            PolicyAction with determined state and action list
        """
        current_state = self._block_state.get(block_id, 'NORMAL')
        target_tier = self._get_tier(R)

        # Workload-aware escalation for hot random writes under elevated risk.
        if workload_label == 'RANDOM_WRITE' and workload_confidence >= 0.55 and R >= 0.65:
            target_tier = max(target_tier, 3)

        target_state = self.TIER_NAMES[target_tier]

        # Hysteresis: only escalate after consecutive threshold exceed
        current_tier = self.TIER_NAMES.index(current_state)
        if target_tier > current_tier:
            count = self._consecutive_exceed.get(block_id, 0) + 1
            self._consecutive_exceed[block_id] = count
            if count < self.HYSTERESIS_COUNT:
                target_state = current_state
                target_tier = current_tier
            else:
                self._consecutive_exceed[block_id] = 0
        elif target_tier <= current_tier:
            self._consecutive_exceed[block_id] = 0
            # Allow de-escalation without hysteresis
            if target_tier < current_tier:
                target_state = self.TIER_NAMES[target_tier]

        # Determine actions
        actions = self._determine_actions(
            block_id,
            target_state,
            R,
            workload_label=workload_label,
            workload_confidence=workload_confidence,
        )

        # Update state
        old_state = self._block_state.get(block_id, 'NORMAL')
        self._block_state[block_id] = target_state

        # Log state transitions
        if target_state != old_state:
            log_entry = {
                'timestamp': time.time(),
                'block_id': block_id,
                'old_state': old_state,
                'new_state': target_state,
                'R': round(R, 4),
                'R_lo': round(R_lo, 4),
                'R_hi': round(R_hi, 4),
                'actions': actions,
            }
            self._action_log.append(log_entry)
            if len(self._action_log) > 500:
                self._action_log = self._action_log[-500:]

        action = PolicyAction(
            block_id=block_id,
            state=target_state,
            actions=actions,
            R=R,
            R_lo=R_lo,
            R_hi=R_hi,
            timestamp=time.time(),
        )

        # Trigger HERALD for high-risk states
        if self._herald and target_state in ('AGGRESSIVE_INTERVENTION', 'IMMEDIATE_RETIREMENT'):
            try:
                alert_type = 0x03 if target_state == 'AGGRESSIVE_INTERVENTION' else 0x04
                self._herald.send_alert(
                    R=R,
                    alert_type=alert_type,
                    block_zone=block_id // 64,
                    pe_cycles=0,
                    temperature=45,
                )
            except Exception:
                pass

        return action

    def _get_tier(self, R: float) -> int:
        """Map risk score to tier index (0-4)."""
        for i, threshold in enumerate(self.TIER_THRESHOLDS):
            if R < threshold:
                return i
        return 4

    def _determine_actions(
        self,
        block_id: int,
        state: str,
        R: float,
        workload_label: str = 'MIXED_WORKLOAD',
        workload_confidence: float = 0.5,
    ) -> list[str]:
        """Determine maintenance actions for the given state."""
        actions = []

        if state == 'NORMAL':
            actions.append('TELEMETRY_1000_CYCLES')
        elif state == 'ELEVATED_MONITORING':
            actions.append('TELEMETRY_250_CYCLES')
            actions.append('SET_RHB_FLAG')
        elif state == 'ACTIVE_MITIGATION':
            actions.append('TELEMETRY_100_CYCLES')
            if self._active_migrations < self.MAX_CONCURRENT_MIGRATIONS:
                actions.append('TRIGGER_MIGRATION')
            actions.append('ECC_RATE_PLUS_10')
            actions.append('WRITE_QUOTA_MINUS_50')
        elif state == 'AGGRESSIVE_INTERVENTION':
            if self._active_migrations < self.MAX_CONCURRENT_MIGRATIONS:
                actions.append('PRIORITY_MIGRATION')
            actions.append('HERALD_ALERT')
            actions.append('ECC_RATE_PLUS_20')
        elif state == 'IMMEDIATE_RETIREMENT':
            actions.append('COMPLETE_MIGRATION')
            actions.append('BBM_RETIREMENT')
            actions.append('HERALD_URGENT')

        # Workload-aware policy hints.
        if workload_confidence >= 0.55:
            if workload_label == 'RANDOM_WRITE':
                if R >= 0.50:
                    actions.append('ECC_STRENGTH_BOOST')
                    actions.append('PRIORITIZE_WEAR_LEVELING')
                    actions.append('MIGRATION_PRIORITY_HIGH')
            elif workload_label == 'SEQUENTIAL_WRITE':
                actions.append('BALANCED_WEAR_LEVELING')
                if state in ('ACTIVE_MITIGATION', 'AGGRESSIVE_INTERVENTION'):
                    actions.append('SEQUENTIAL_GC_OPTIMIZE')
            elif workload_label == 'READ_HEAVY':
                actions.append('READ_DISTURB_GUARD')
                if R < 0.50:
                    actions.append('ECC_STABILITY_MODE')
            else:
                actions.append('ADAPTIVE_WEAR_BALANCE')

        return actions

    def get_state(self, block_id: int) -> str:
        """Get current AMPE state for a block."""
        return self._block_state.get(block_id, 'NORMAL')

    def get_action_log(self) -> list[dict]:
        """Return the action log for the API."""
        return list(self._action_log)

    def get_state_summary(self) -> dict[str, int]:
        """Count blocks in each state."""
        summary = {name: 0 for name in self.TIER_NAMES}
        for state in self._block_state.values():
            summary[state] = summary.get(state, 0) + 1
        return summary
