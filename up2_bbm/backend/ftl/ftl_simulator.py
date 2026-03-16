"""Flash Translation Layer simulator — drives the UP²-BBM vs baseline comparison."""
from __future__ import annotations
import numpy as np

from core.nand_physics import NANDPhysicsModel
from core.up2_bbm import UP2BBM
from core.baseline_bbt import BaselineBBT
from ftl.workload_generator import WorkloadGenerator


class FTLSimulator:
    WORKLOAD_PROFILES = {
        'sequential_write': {'wear_skew': 1.0,  'hotspot_pct': 0.05},
        'random_write':     {'wear_skew': 3.5,  'hotspot_pct': 0.10},
        'read_intensive':   {'wear_skew': 0.3,  'hotspot_pct': 0.02},
    }
    current_workload = 'sequential_write'
    def __init__(self, total_blocks: int = 1024, pe_max: int = 3000, seed: int = 42):
        self.physics = NANDPhysicsModel(total_blocks, pe_max, seed=seed)
        self.up2 = UP2BBM(total_blocks)
        self.baseline = BaselineBBT(total_blocks)
        self.total_blocks = total_blocks
        self.current_step = 0
        self.event_log: list[dict] = []
        self.predictive_catches = 0
        self.ml_engine = None  # set externally

        # Wire WLHM: physics model needs UP2BBM ref for wordline decay
        self.physics.up2_bbm_ref = self.up2

        # LDPC engine with AMPE-driven code rate
        from core.ldpc_engine import LDPCEngine
        self.ldpc_engine = LDPCEngine()

        # Initialize both BBTs with factory bad blocks
        for block in self.physics.blocks:
            if block.is_factory_bad:
                self.up2.mark_bad(block.pba, 'FACTORY_BAD')
                self.baseline.mark_bad(block.pba, factory=True)

        self._zipf_weights = WorkloadGenerator.generate_zipf_weights(total_blocks)
        self._rng = np.random.RandomState(seed)

    def step(self, n_ops: int = 10) -> dict:
        new_events: list[dict] = []

        for _ in range(n_ops):
            # Pick random PBA — apply hotspot skew from workload profile
            profile = self.WORKLOAD_PROFILES.get(
                self.current_workload,
                self.WORKLOAD_PROFILES['sequential_write'],
            )
            if self._rng.random() < profile['hotspot_pct']:
                # Hotspot zone: blocks 10-30
                pba = int(self._rng.choice(range(10, min(30, self.total_blocks))))
            else:
                pba = int(self._rng.choice(self.total_blocks, p=self._zipf_weights))
            block = self.physics.blocks[pba]

            if block.is_bad:
                continue  # skip bad blocks

            # PRB check: skip blocks staged for migration
            if hasattr(self.up2, 'prb') and self.up2.prb and self.up2.prb.should_avoid(pba):
                continue

            # Randomly choose: read (70%) or write (30%)
            is_write = self._rng.random() < 0.3

            if is_write:
                erase_result = self.physics.perform_erase(block)
                prog_result = self.physics.perform_program(block)

                if erase_result['failed']:
                    # PRB escalation — remove from staging if present
                    if hasattr(self.up2, 'prb') and self.up2.prb:
                        self.up2.prb.escalate_to_bbt(block.pba)
                    # Mark bad in both systems
                    wl_idx = self._rng.randint(0, 32)
                    self.up2.mark_bad(block.pba, 'RUNTIME_BAD', wl_index=wl_idx)
                    self.baseline.mark_bad(block.pba)
                    event = {
                        'pba': block.pba, 'event': 'RUNTIME_BAD',
                        'predictive': False, 'pe_count': block.pe_count,
                    }
                    new_events.append(event)
                    self.event_log.append(event)
            else:
                read_result = self.physics.perform_read(block)

            # Update health score via UP²-BBM HSE
            score = self.up2.update_health(block)

            # Predictive flagging (UP²-BBM only)
            if score < 25 and not block.is_bad and not block.is_pre_bad:
                block.is_pre_bad = True
                self.up2.mark_bad(
                    block.pba, 'PRE_BAD', is_predictive=True,
                    wl_index=self._rng.randint(0, 32),
                )
                self.predictive_catches += 1
                event = {
                    'pba': block.pba, 'event': 'PRE_BAD',
                    'predictive': True, 'health_score': score,
                }
                new_events.append(event)
                self.event_log.append(event)

        # Query both BBT systems for a sample of PBAs
        sample_size = min(20, self.total_blocks)
        sample_pbas = self._rng.choice(self.total_blocks, size=sample_size, replace=False)
        for spba in sample_pbas:
            self.up2.is_bad(int(spba))
            self.baseline.is_bad(int(spba))

        self.current_step += 1

        # AMPE → LDPC feedback: set code rate based on worst block state
        try:
            prism = getattr(self, '_prism_engine_ref', None)
            if prism is not None:
                all_states = list(getattr(prism.policy_engine, '_block_states', {}).values())
                PRIORITY = ['RETIRE', 'AGGRESSIVE', 'ACTIVE', 'ELEVATED', 'NORMAL']
                worst_state = 'NORMAL'
                for state in PRIORITY:
                    if state in all_states:
                        worst_state = state
                        break
                self.ldpc_engine.set_ampe_state(worst_state, self.current_step)
        except Exception:
            pass

        # Build baseline stats
        bad_count_baseline = int(np.sum(self.baseline.table != BaselineBBT.GOOD))
        bl = self.baseline.query_latencies_ns
        if bl:
            sorted_bl = sorted(bl)
            n_bl = len(sorted_bl)
            baseline_stats = {
                'bad_count': bad_count_baseline,
                'memory_kb': round(self.baseline.memory_bytes / 1024, 4),
                'p50_latency_ns': round(sorted_bl[n_bl // 2], 2),
                'p99_latency_ns': round(sorted_bl[min(int(n_bl * 0.99), n_bl - 1)], 2),
                'erase_count': self.baseline.erase_count,
            }
        else:
            baseline_stats = {
                'bad_count': bad_count_baseline,
                'memory_kb': round(self.baseline.memory_bytes / 1024, 4),
                'p50_latency_ns': 50, 'p99_latency_ns': 55,
                'erase_count': self.baseline.erase_count,
            }

        # ML predictions (if engine attached)
        ml_predictions = []
        if self.ml_engine is not None:
            try:
                preds = self.ml_engine.batch_predict_all(
                    self.physics.blocks, self.physics
                )
                ml_predictions = preds[:20]
            except Exception:
                pass

        return {
            'step': self.current_step,
            'blocks': [b.to_dict() for b in self.physics.blocks],
            'up2_stats': self.up2.get_stats(),
            'baseline_stats': baseline_stats,
            'new_events': new_events,
            'total_bad_blocks_up2': len(self.up2.bad_blocks),
            'total_bad_blocks_baseline': bad_count_baseline,
            'predictive_catches': self.predictive_catches,
            'ml_predictions': ml_predictions,
            'ldpc_rate_label': self.ldpc_engine.rate_label,
            'ldpc_ampe_state': self.ldpc_engine._ampe_state,
            'prb_count': (
                self.up2.prb.size
                if hasattr(self.up2, 'prb') and self.up2.prb
                else 0
            ),
            'prb_blocks': (
                self.up2.prb.get_migration_queue(5)
                if hasattr(self.up2, 'prb') and self.up2.prb
                else []
            ),
        }


if __name__ == '__main__':
    import json
    sim = FTLSimulator(total_blocks=256, seed=42)
    print("Running 100-step standalone simulation...")
    for i in range(100):
        snap = sim.step(n_ops=20)
        if snap['new_events']:
            for ev in snap['new_events']:
                print(f"  Step {snap['step']}: {ev}")
    stats = snap['up2_stats']
    bs = snap['baseline_stats']
    print(f"\n=== FINAL STATS (step {snap['step']}) ===")
    print(f"UP²-BBM bad blocks: {stats['total_bad_blocks']}")
    print(f"Baseline bad blocks: {bs['bad_count']}")
    print(f"UP²-BBM memory: {stats['total_memory_kb']:.3f} KB")
    print(f"Baseline memory: {bs['memory_kb']:.3f} KB")
    print(f"UP²-BBM P50/P99: {stats['p50_latency_ns']:.1f} / {stats['p99_latency_ns']:.1f} ns")
    print(f"Baseline P50/P99: {bs['p50_latency_ns']:.1f} / {bs['p99_latency_ns']:.1f} ns")
    print(f"Predictive catches: {snap['predictive_catches']}")
    print(f"ZSL wear ratio: {stats['zsl_vs_bbt_wear_ratio']:.2f}x")
